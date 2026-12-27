cmake_minimum_required(VERSION 3.13)

set(PICO_BOARD pico CACHE STRING "Board type")
include(pico_sdk_import.cmake)

project(mic_stream C CXX ASM)
set(CMAKE_C_STANDARD 11)
set(CMAKE_CXX_STANDARD 17)

pico_sdk_init()

add_executable(mic_stream main.c)

target_link_libraries(mic_stream
    pico_stdlib
    hardware_adc
    hardware_dma
)

# USB CDC serial for streaming; UART disabled. No CRLF translation (binary data).
pico_enable_stdio_usb(mic_stream 1)
pico_enable_stdio_uart(mic_stream 0)
target_compile_definitions(mic_stream PRIVATE PICO_STDIO_ENABLE_CRLF_SUPPORT=0)

pico_add_extra_outputs(mic_stream)
