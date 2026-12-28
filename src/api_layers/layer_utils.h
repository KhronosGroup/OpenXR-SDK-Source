// Copyright (c) 2025-2026 The Khronos Group Inc.
// Copyright (c) 2025 Collabora, Ltd.
//
// SPDX-License-Identifier: Apache-2.0

#pragma once

#include <xr_generated_dispatch_table.h>
#include "validation_utils.h"

#include <algorithm>
#include <cctype>
#include <chrono>
#include <cstring>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <inttypes.h>
#include <memory>
#include <mutex>
#include <sstream>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <utility>
#include <vector>

#ifdef __ANDROID__
#include "android/log.h"
#endif

class LockedDispatchTable {
   public:
    LockedDispatchTable() = default;
    LockedDispatchTable(const LockedDispatchTable&) = delete;
    LockedDispatchTable(LockedDispatchTable&&) = delete;

    void Reset(std::unique_ptr<XrGeneratedDispatchTable>&& newTable = {});

    template <typename PFN>
    PFN Get(PFN(XrGeneratedDispatchTable::*p)) {
        std::unique_lock<std::mutex> lock{m_mutex};
        return m_dispatch.get()->*p;
    }

    bool isValid() { return m_dispatch.get() != nullptr; }

   private:
    std::unique_ptr<XrGeneratedDispatchTable> m_dispatch{};
    std::mutex m_mutex;
};

enum ValidationRecordType {
    RECORD_NONE = 0,
    RECORD_TEXT_COUT,
    RECORD_TEXT_FILE,
    RECORD_HTML_FILE,
};

enum UsageDebugSeverity {
    DEBUG_SEVERITY_DEBUG = 0,
    DEBUG_SEVERITY_INFO = 7,
    DEBUG_SEVERITY_WARNING = 14,
    DEBUG_SEVERITY_ERROR = 21,
};

struct XrObjectInfo {
    uint64_t handle;
    XrObjectType type;
    std::string type_name;
    XrObjectInfo() = default;
    XrObjectInfo(uint64_t h, XrObjectType t, std::string s) : handle(h), type(t), type_name(s) {}
};

class ValidationLogger {
   public:
    static ValidationLogger& GetInstance() {
        static ValidationLogger logger;
        return logger;
    }

    XrResult Initialize(std::string layer_name, std::string layer_log_name, std::string export_type_property_name,
                        std::string file_name_property_name);
    void LogMessage(const std::string& message_id, UsageDebugSeverity message_severity, const std::string& command_name,
                    const DebugUtilsData* debug_data, const std::string& message,
                    const std::vector<XrObjectInfo>& objects_info = {});
    void AddDebugMessenger(XrDebugUtilsMessengerCreateInfoEXT* createInfo, XrDebugUtilsMessengerEXT messenger);
    void RemoveDebugMessenger(XrDebugUtilsMessengerEXT messenger);
    std::vector<XrDebugUtilsMessengerEXT> GetDebugMessengers();
    // Used to turn off the text output unless a user indicates they wanted it
    void DisableFileLogging() {
        if (!m_user_defined_output) m_type = RECORD_NONE;
    }
    void Shutdown();

   private:
    std::string m_layer_name;
    std::string m_layer_log_name;
    bool m_initialized;
    bool m_user_defined_output;
    ValidationRecordType m_type;
    std::string m_file_name;
    std::vector<UniqueCoreValidationMessengerInfo> m_debug_messengers;

    std::mutex m_debug_messenger_mutex = {};
    std::mutex m_record_mutex = {};

    bool WriteHtmlHeader();
    bool WriteHtmlFooter();

    // Get the current time as a string
    std::string GenerateTimestamp() {
        auto now = std::chrono::system_clock::now();
        std::time_t now_c = std::chrono::system_clock::to_time_t(now);
        std::tm local_tm = *std::localtime(&now_c);
        std::ostringstream oss;
        oss << std::put_time(&local_tm, "%Y-%m-%d %H:%M:%S");
        return oss.str();
    }
};
