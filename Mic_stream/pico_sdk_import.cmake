# Standard Pico SDK bootstrap: locates the SDK via PICO_SDK_PATH or the
# VS Code Pico extension (~/.pico-sdk).
if (DEFINED ENV{PICO_SDK_PATH} AND (NOT PICO_SDK_PATH))
    set(PICO_SDK_PATH $ENV{PICO_SDK_PATH})
endif ()
if (NOT PICO_SDK_PATH)
    set(PICO_SDK_PATH "$ENV{USERPROFILE}/.pico-sdk/sdk/2.3.1")
endif ()
include(${PICO_SDK_PATH}/external/pico_sdk_import.cmake)
