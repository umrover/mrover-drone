cmake_minimum_required(VERSION 3.25)
project(drone_viewer LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 23)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

if (APPLE)
    enable_language(OBJCXX)
    set(CMAKE_OBJCXX_STANDARD 23)
    set(CMAKE_OBJCXX_STANDARD_REQUIRED 23)
    set(CMAKE_IGNORE_PATH /opt/homebrew)
    add_link_options(LINER:-dead_strip_dylibs)
endif ()

find_package(ament_cmake REQUIRED)

# skip building viewer if Dawn/ImGui haven't been fetched
find_package(Threads QUIET)
list(PREPEND CMAKE_PREFIX_PATH "${CMAKE_CURRENT_LIST_DIR}/../deps/dawn-prebuilt")
find_package(Dawn QUIET)
if (NOT Dawn_FOUND OR NOT EXISTS "${CMAKE_CURRENT_LIST_DIR}/../deps/imgui-src/imgui.cpp")
    message(STATUS "Dawn or ImGui not found in deps/ - skipping drone_viewer target.")
    ament_package()
    return()
endif ()

add_library(webgpu ALIAS dawn::webgpu_dawn)

# ROS 2 dependencies
find_package(rclcpp REQUIRED)
find_package(rclcpp_components REQUIRED)
find_package(nav_msgs REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(mavros_msgs REQUIRED)
find_package(tf2 REQUIRED)
find_package(tf2_ros REQUIRED)
find_package(urdf REQUIRED)
find_package(ament_index_cpp REQUIRED)
find_package(yaml-cpp REQUIRED)
find_package(magic_enum REQUIRED)

# Graphics / math dependencies (from Pixi)
find_package(Assimp NAMES Assimp assimp REQUIRED)
find_package(Bullet REQUIRED)
find_package(glfw3 REQUIRED)
find_package(Eigen3 REQUIRED)
find_package(OpenCV REQUIRED)
find_package(manif QUIET)

if (NOT APPLE)
    find_package(TBB REQUIRED)
    link_libraries(TBB::tbb)
endif ()

# imgui
set(imgui_SOURCE_DIR "${CMAKE_CURRENT_LIST_DIR}/../deps/imgui-src")
add_library(imgui STATIC
    ${imgui_SOURCE_DIR}/imgui.cpp
    ${imgui_SOURCE_DIR}/imgui_draw.cpp
    ${imgui_SOURCE_DIR}/imgui_tables.cpp
    ${imgui_SOURCE_DIR}/imgui_widgets.cpp
    ${imgui_SOURCE_DIR}/backends/imgui_impl_glfw.cpp
    ${imgui_SOURCE_DIR}/backends/imgui_impl_wgpu.cpp
)
target_include_directories(imgui SYSTEM PUBLIC ${imgui_SOURCE_DIR} ${imgui_SOURCE_DIR}/backends)
target_compile_definitions(imgui PUBLIC IMGUI_IMPL_WEBGPU_BACKEND_DAWN)
target_link_libraries(imgui PUBLIC glfw webgpu)
if (APPLE)
    set_source_files_properties(
        ${imgui_SOURCE_DIR}/backends/imgui_impl_wgpu.cpp
        PROPERTIES LANGUAGE OBJCXX
    )
endif ()

# webgpu c++ wrapper & glfw surface glue
add_library(webgpu_hpp INTERFACE)
target_include_directories(webgpu_hpp SYSTEM INTERFACE ${CMAKE_CURRENT_LIST_DIR}/../deps/webgpuhpp)
add_subdirectory(
    ${CMAKE_CURRENT_LIST_DIR}/../deps/glfw3webgpu
    ${CMAKE_CURRENT_BINARY_DIR}/glfw3webgpu-build
    EXCLUDE_FROM_ALL
    SYSTEM)

# copied mrover helper libraries
file(GLOB LIE_SOURCES CONFIGURE_DEPENDS lie/*.cpp)
if (LIE_SOURCES)
    add_library(lie STATIC ${LIE_SOURCES})
    target_include_directories(lie PUBLIC ${CMAKE_CURRENT_LIST_DIR}/lie)
    target_link_libraries(lie Eigen3::Eigen)
    if (manif_found)
        target_link_libraries(lie MANIF::manif)
    endif ()
    ament_target_dependencies(lie rclcpp geometry_msgs tf2 tf2_ros)
endif()

# main drone_viewer executable
file(GLOB SIM_SOURCES CONFIGURE_DEPENDS simulator/*.cpp)
add_executable(drone_viewer ${SIM_SOURCES})
target_precompile_headers(drone_viewer PRIVATE simulator/pch.hpp)
set_source_files_properties(simulator/simulator.render.cpp PROPERTIES SKIP_PRECOMPILE_HEADERS ON)
target_include_directories(drone_viewer PRIVATE
    ${CMAKE_CURRENT_LIST_DIR}
    ${CMAKE_CURRENT_LIST_DIR}/lie
    ${CMAKE_CURRENT_LIST_DIR}/simulator
    ${CMAKE_CURRENT_LIST_DIR}/units
    ${CMAKE_CURRENT_LIST_DIR}/loop_profiler
    ${CMAKE_CURRENT_LIST_DIR}/parameter_utils
)
target_include_directories(drone_viewer SYSTEM PRIVATE ${BULLET_INCLUDE_DIRS} ${OpenCV_INCLUDE_DIRS})

ament_target_dependencies(drone_viewer
    rclcpp rclcpp_components nav_msgs sensor_msgs geometry_msgs
    mavros_msgs tf2 tf2_ros urdf ament_index_cpp
)
target_link_libraries(drone_viewer
    assimp::assimp glfw3webgpu webgpu glfw webgpu_hpp imgui
    Eigen3::Eigen opencv_core opencv_imgcodecs opencv_imgproc
    yaml-cpp::yaml-cpp magic_enum::magic_enum
    ${BULLET_LIBRARIES}
    lie
)

install(TARGETS drone_viewer DESTINATION lib/${PROJECT_NAME})
install(DIRECTORY simulator/shaders DESTINATION share/${PROJECT_NAME})
install(DIRECTORY urdf DESTINATION share/${PROJECT_NAME})

ament_package()
