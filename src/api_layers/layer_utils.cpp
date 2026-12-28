// Copyright (c) 2025-2026 The Khronos Group Inc.
// Copyright (c) 2025 Collabora, Ltd.
//
// SPDX-License-Identifier: Apache-2.0

#include "layer_utils.h"
#include "object_info.h"
#include "platform_utils.hpp"

void LockedDispatchTable::Reset(std::unique_ptr<XrGeneratedDispatchTable> &&newTable) {
    std::unique_lock<std::mutex> lock{m_mutex};
    m_dispatch = std::move(newTable);
}

XrResult ValidationLogger::Initialize(std::string layer_name, std::string layer_log_name, std::string export_type_property_name,
                                      std::string file_name_property_name) {
#if !defined(ANDROID)
    std::string export_type = PlatformUtilsGetEnv(export_type_property_name.c_str());
    std::string file_name = PlatformUtilsGetEnv(file_name_property_name.c_str());
#else
    std::string export_type = PlatformUtilsGetAndroidSystemProperty(export_type_property_name.c_str());
    std::string file_name = PlatformUtilsGetAndroidSystemProperty(file_name_property_name.c_str());
#endif

    bool first_time = !m_initialized;

    m_layer_name = layer_name;
    m_layer_log_name = layer_log_name;
    m_user_defined_output = false;
    m_initialized = true;
    m_type = RECORD_TEXT_COUT;

    if (!file_name.empty()) {
        m_file_name = file_name;
        m_type = RECORD_TEXT_FILE;
        m_user_defined_output = true;
    }

    if (!export_type.empty()) {
        std::string export_type_lower = export_type;
        std::transform(export_type.begin(), export_type.end(), export_type_lower.begin(),
                       [](unsigned char c) { return static_cast<char>(std::tolower(c)); });

        if (export_type_lower == "html" && first_time) {
            m_type = RECORD_HTML_FILE;
            if (!WriteHtmlHeader()) {
                return XR_ERROR_INITIALIZATION_FAILED;
            }
        } else if (export_type_lower == "none") {
            m_type = RECORD_NONE;
        }
    }
    std::cerr << m_layer_name << " output type: " << (export_type.empty() ? "text" : export_type)
              << ", first time = " << (first_time ? "true" : "false") << std::endl;

    return XR_SUCCESS;
}

void ValidationLogger::AddDebugMessenger(XrDebugUtilsMessengerCreateInfoEXT *createInfo, XrDebugUtilsMessengerEXT messenger) {
    UniqueCoreValidationMessengerInfo new_messenger_info(new CoreValidationMessengerInfo);
    new_messenger_info->messenger = messenger;
    new_messenger_info->create_info = createInfo;
    std::unique_lock<std::mutex> lock(m_debug_messenger_mutex);
    m_debug_messengers.push_back(std::move(new_messenger_info));
};

void ValidationLogger::RemoveDebugMessenger(XrDebugUtilsMessengerEXT messenger) {
    std::unique_lock<std::mutex> lock(m_debug_messenger_mutex);
    vector_remove_if_and_erase(m_debug_messengers,
                               [=](UniqueCoreValidationMessengerInfo const &info) { return info->messenger == messenger; });
}

std::vector<XrDebugUtilsMessengerEXT> ValidationLogger::GetDebugMessengers() {
    std::unique_lock<std::mutex> lock(m_debug_messenger_mutex);
    std::vector<XrDebugUtilsMessengerEXT> messengers;
    messengers.reserve(m_debug_messengers.size());
    for (const auto &messenger_info : m_debug_messengers) {
        messengers.push_back(messenger_info->messenger);
    }
    return messengers;
}

void ValidationLogger::LogMessage(const std::string &message_id, UsageDebugSeverity message_severity,
                                  const std::string &command_name, const DebugUtilsData *debug_data, const std::string &message,
                                  const std::vector<XrObjectInfo> &objects_info) {
    if (m_initialized) {
        std::unique_lock<std::mutex> mlock(m_record_mutex);

        // Generate a timestamp
        std::string timestamp = GenerateTimestamp();

        // Debug Utils items (in case we need them)
        XrDebugUtilsMessageSeverityFlagsEXT debug_utils_severity = 0;

        std::string severity_string;
        switch (message_severity) {
            case DEBUG_SEVERITY_DEBUG:
                severity_string = "VALIDATION_DEBUG";
                debug_utils_severity = XR_DEBUG_UTILS_MESSAGE_SEVERITY_VERBOSE_BIT_EXT;
                break;
            case DEBUG_SEVERITY_INFO:
                severity_string = "VALIDATION_INFO";
                debug_utils_severity = XR_DEBUG_UTILS_MESSAGE_SEVERITY_INFO_BIT_EXT;
                break;
            case DEBUG_SEVERITY_WARNING:
                severity_string = "VALIDATION_WARNING";
                debug_utils_severity = XR_DEBUG_UTILS_MESSAGE_SEVERITY_WARNING_BIT_EXT;
                break;
            case DEBUG_SEVERITY_ERROR:
                severity_string = "VALIDATION_ERROR";
                debug_utils_severity = XR_DEBUG_UTILS_MESSAGE_SEVERITY_ERROR_BIT_EXT;
                break;
            default:
                severity_string = "VALIDATION_UNKNOWN";
                break;
        }
        NamesAndLabels names_and_labels;

        // Check if we have any debug_data passed in, this means our layer has instance information which we can send information to
        // debug messengers.
        if (nullptr != debug_data) {
            if (!m_debug_messengers.empty()) {
                std::vector<XrSdkLogObjectInfo> objects;

                // Setup our callback data once
                XrDebugUtilsMessengerCallbackDataEXT callback_data = {XR_TYPE_DEBUG_UTILS_MESSENGER_CALLBACK_DATA_EXT};
                callback_data.messageId = message_id.c_str();
                callback_data.functionName = command_name.c_str();
                callback_data.message = message.c_str();
                if (!debug_data->Empty()) {
                    names_and_labels = debug_data->PopulateNamesAndLabels(std::move(objects));
                    names_and_labels.PopulateCallbackData(callback_data);
                }

                // Loop through all active messengers and give each a chance to output information
                for (const auto &debug_messenger : m_debug_messengers) {
                    CoreValidationMessengerInfo *validation_messenger_info = debug_messenger.get();
                    XrDebugUtilsMessengerCreateInfoEXT *messenger_create_info = validation_messenger_info->create_info;
                    // If a callback exists, and the message is of a type this callback cares about, call it.
                    if (nullptr != messenger_create_info->userCallback &&
                        0 != (messenger_create_info->messageSeverities & debug_utils_severity) &&
                        0 != (messenger_create_info->messageTypes & XR_DEBUG_UTILS_MESSAGE_TYPE_VALIDATION_BIT_EXT)) {
                        messenger_create_info->userCallback(debug_utils_severity, XR_DEBUG_UTILS_MESSAGE_TYPE_VALIDATION_BIT_EXT,
                                                            &callback_data, messenger_create_info->userData);
                    }
                }
            }
        }

        switch (m_type) {
            case RECORD_TEXT_COUT: {
#if defined(ANDROID)
#define ALOGI(...)       \
    printf(__VA_ARGS__); \
    __android_log_print(ANDROID_LOG_INFO, m_layer_log_name.c_str(), __VA_ARGS__)
#else
#define ALOGI(...) printf(__VA_ARGS__)
#endif
                ALOGI("[%s][%s|%s|%s]: %s \n", timestamp.c_str(), severity_string.c_str(), message_id.c_str(), command_name.c_str(),
                      message.c_str());
                if (!objects_info.empty()) {
                    ALOGI("  Objects:\n");
                    uint32_t count = 0;
                    for (const auto &object_info : objects_info) {
                        std::string hexString = Uint64ToHexString(object_info.handle);
                        ALOGI("   [%" PRIu32 "] - %s (%s)\n", count++, object_info.type_name.c_str(), hexString.c_str());
                    }
                }
                if (!names_and_labels.labels.empty()) {
                    ALOGI("  Session Labels:\n");
                    uint32_t count = 0;
                    for (const auto &session_label : names_and_labels.labels) {
                        ALOGI("   [%" PRIu32 "] - %s\n", count++, session_label.labelName);
#undef ALOGI
                    }
                }
                break;
            }
            case RECORD_TEXT_FILE: {
                std::ofstream text_file;
                text_file.open(m_file_name, std::ios::out | std::ios::app);
                text_file << "[" << timestamp << "]"  // force code wrap
                          << "[" << severity_string << " | " << message_id << " | " << command_name << "] : " << message
                          << std::endl;

                if (!objects_info.empty()) {
                    text_file << "  Objects:" << std::endl;
                    uint32_t count = 0;
                    for (const auto &object_info : objects_info) {
                        text_file << "   [" << std::to_string(count++) << "] - " << object_info.type_name << " ("
                                  << Uint64ToHexString(object_info.handle) << ")";
                        text_file << std::endl;
                    }
                }
                if (!names_and_labels.labels.empty()) {
                    text_file << "  Session Labels:" << std::endl;
                    uint32_t count = 0;
                    for (const auto &session_label : names_and_labels.labels) {
                        text_file << "   [" << std::to_string(count++) << "] - " << session_label.labelName << std::endl;
                    }
                }
                text_file << std::flush;
                text_file.close();
                break;
            }
            case RECORD_HTML_FILE: {
                std::ofstream text_file;
                text_file.open(m_file_name, std::ios::out | std::ios::app);
                text_file << "<details class='data'>\n";
                std::string header_type = "generalheadertype";
                switch (message_severity) {
                    case DEBUG_SEVERITY_DEBUG:
                        header_type = "debugheadertype";
                        severity_string = "Debug Message";
                        break;
                    case DEBUG_SEVERITY_INFO:
                        severity_string = "Info Message";
                        break;
                    case DEBUG_SEVERITY_WARNING:
                        header_type = "warningheadertype";
                        severity_string = "Warning Message";
                        break;
                    case DEBUG_SEVERITY_ERROR:
                        header_type = "errorheadertype";
                        severity_string = "Error Message";
                        break;
                    default:
                        severity_string = "Unknown Message";
                        break;
                }
                text_file << "   <summary>\n"
                          << "      <div class='timestampval'>[" << timestamp << "]</div>\n"
                          << "      <div class='" << header_type << "'>" << severity_string << "</div>\n"
                          << "      <div class='headerval'>" << command_name << "</div>\n"
                          << "      <div class='headervar'>" << message_id << "</div>\n"
                          << "   </summary>\n";
                text_file << "   <div class='data'>\n";
                text_file << "      <div class='val'>" << message << "</div>\n";
                if (!objects_info.empty()) {
                    text_file << "      <details class='data'>\n";
                    text_file << "         <summary>\n";
                    text_file << "            <div class='type'>Relevant OpenXR Objects</div>\n";
                    text_file << "         </summary>\n";
                    uint32_t count = 0;
                    for (const auto &object_info : objects_info) {
                        text_file << "         <div class='data'>\n";
                        text_file << "             <div class='var'>[" << count++ << "]</div>\n";
                        text_file << "             <div class='type'>" << object_info.type_name << "</div>\n";
                        text_file << "             <div class='val'>" << Uint64ToHexString(object_info.handle) << "</div>\n";
                        text_file << "         </div>\n";
                    }
                    text_file << "      </details>\n";
                    text_file << std::flush;
                }
                if (!names_and_labels.labels.empty()) {
                    text_file << "      <details class='data'>\n";
                    text_file << "         <summary>\n";
                    text_file << "            <div class='type'>Relevant Session Labels</div>\n";
                    text_file << "         </summary>\n";
                    uint32_t count = 0;
                    for (const auto &session_label : names_and_labels.labels) {
                        text_file << "         <div class='data'>\n";
                        text_file << "             <div class='var'>[" << count++ << "]</div>\n";
                        text_file << "             <div class='type'>" << session_label.labelName << "</div>\n";
                        text_file << "         </div>\n";
                    }
                    text_file << "      </details>\n";
                }
                text_file << "   </div>\n";
                text_file << "</details>\n";
                break;
            }
            default:
                break;
        }
    }
}

bool ValidationLogger::WriteHtmlHeader() {
    try {
        std::unique_lock<std::mutex> mlock(m_record_mutex);
        std::ofstream html_file;
        html_file.open(m_file_name, std::ios::out);
        html_file << "<!doctype html>\n"
                     "<html>\n"
                     "    <head>\n"
                     "        <title>OpenXR "
                  << m_layer_name
                  << "</title>\n"
                     "        <style type='text/css'>\n"
                     "        html {\n"
                     "            background-color: #0b1e48;\n"
                     "            background-image: url('https://vulkan.lunarg.com/img/bg-starfield.jpg');\n"
                     "            background-position: center;\n"
                     "            -webkit-background-size: cover;\n"
                     "            -moz-background-size: cover;\n"
                     "            -o-background-size: cover;\n"
                     "            background-size: cover;\n"
                     "            background-attachment: fixed;\n"
                     "            background-repeat: no-repeat;\n"
                     "            height: 100%;\n"
                     "        }\n"
                     "        #header {\n"
                     "            z-index: -1;\n"
                     "        }\n"
                     "        #header>img {\n"
                     "            position: absolute;\n"
                     "            width: 160px;\n"
                     "            margin-left: -280px;\n"
                     "            top: -10px;\n"
                     "            left: 50%;\n"
                     "        }\n"
                     "        #header>h1 {\n"
                     "            font-family: Arial, 'Helvetica Neue', Helvetica, sans-serif;\n"
                     "            font-size: 48px;\n"
                     "            font-weight: 200;\n"
                     "            text-shadow: 4px 4px 5px #000;\n"
                     "            color: #eee;\n"
                     "            position: absolute;\n"
                     "            width: 600px;\n"
                     "            margin-left: -80px;\n"
                     "            top: 8px;\n"
                     "            left: 50%;\n"
                     "        }\n"
                     "        body {\n"
                     "            font-family: Consolas, monaco, monospace;\n"
                     "            font-size: 14px;\n"
                     "            line-height: 20px;\n"
                     "            color: #eee;\n"
                     "            height: 100%;\n"
                     "            margin: 0;\n"
                     "            overflow: hidden;\n"
                     "        }\n"
                     "        #wrapper {\n"
                     "            background-color: rgba(0, 0, 0, 0.7);\n"
                     "            border: 1px solid #446;\n"
                     "            box-shadow: 0px 0px 10px #000;\n"
                     "            padding: 8px 12px;\n"
                     "            display: inline-block;\n"
                     "            position: absolute;\n"
                     "            top: 80px;\n"
                     "            bottom: 25px;\n"
                     "            left: 50px;\n"
                     "            right: 50px;\n"
                     "            overflow: auto;\n"
                     "        }\n"
                     "        details>*:not(summary) {\n"
                     "            margin-left: 22px;\n"
                     "        }\n"
                     "        summary:only-child {\n"
                     "            display: block;\n"
                     "            padding-left: 15px;\n"
                     "        }\n"
                     "        details>summary:only-child::-webkit-details-marker {\n"
                     "            display: none;\n"
                     "            padding-left: 15px;\n"
                     "        }\n"
                     "        .headervar, .generalheadertype, .warningheadertype, .errorheadertype, .debugheadertype, .headerval, "
                     ".timestampval {\n"
                     "            display: inline;\n"
                     "            margin: 0 9px;\n"
                     "        }\n"
                     "        .var, .type, .val {\n"
                     "            display: inline;\n"
                     "            margin: 0 6px;\n"
                     "        }\n"
                     "        .warningheadertype, .type {\n"
                     "            color: #dce22f;\n"
                     "        }\n"
                     "        .errorheadertype, .type {\n"
                     "            color: #ff1616;\n"
                     "        }\n"
                     "        .debugheadertype, .type {\n"
                     "            color: #888;\n"
                     "        }\n"
                     "        .generalheadertype, .type {\n"
                     "            color: #acf;\n"
                     "        }\n"
                     "        .headerval, .val {\n"
                     "            color: #afa;\n"
                     "            text-align: right;\n"
                     "        }\n"
                     "        .timestampval {\n"
                     "            color: #888;\n"
                     "        }\n"
                     "        .thd {\n"
                     "            color: #888;\n"
                     "        }\n"
                     "        </style>\n"
                     "    </head>\n"
                     "    <body>\n"
                     "        <div id='header'>\n"
                     "            <img src='https://lunarg.com/wp-content/uploads/2016/02/LunarG-wReg-150.png' />\n"
                     "            <h1>OpenXR "
                  << m_layer_name
                  << "</h1>\n"
                     "        </div>\n"
                     "        <div id='wrapper'>\n";
        return true;
    } catch (...) {
        return false;
    }
}

bool ValidationLogger::WriteHtmlFooter() {
    try {
        std::unique_lock<std::mutex> mlock(m_record_mutex);
        std::ofstream html_file;
        html_file.open(m_file_name, std::ios::out | std::ios::app);
        html_file << "        </div>\n"
                     "    </body>\n"
                     "</html>";

        // Writing the footer means we're done.
        if (m_initialized) {
            m_initialized = false;
            m_type = RECORD_NONE;
        }
        return true;
    } catch (...) {
        return false;
    }
}

void ValidationLogger::Shutdown() {
    if (m_type == RECORD_HTML_FILE) WriteHtmlFooter();
}
