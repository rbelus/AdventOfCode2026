cmake_minimum_required(VERSION 3.20)
project(AdventOfCode LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)
if(NOT CMAKE_BUILD_TYPE AND NOT CMAKE_CONFIGURATION_TYPES)
    set(CMAKE_BUILD_TYPE Release CACHE STRING "" FORCE)
endif()

include(cmake/aoc.cmake)  # reads aoc.json (default_year, languages)

# Prepare a day:            cmake --preset default -DDAY=3                 (year = default_year in aoc.json)
# Prepare a past year:      cmake --preset default -DYEAR=2019 -DDAY=3
# Re-fetch puzzle text:     cmake --preset default -DDAY=3 -DAOC_REFRESH_PUZZLE=ON   (e.g. for part 2)
# One-shot: cleared from the cache *before* doing anything, so even a failed configure can never
# leave them behind (which would re-trigger prepare/downloads on every automatic re-configure).
set(_day "${DAY}")
set(_year "${YEAR}")
set(_refresh OFF)
if(AOC_REFRESH_PUZZLE)
    set(_refresh ON)
endif()
unset(DAY CACHE)
unset(YEAR CACHE)
unset(AOC_REFRESH_PUZZLE CACHE)
if(_year STREQUAL "")
    set(_year ${AOC_DEFAULT_YEAR})
endif()
if(NOT _day STREQUAL "")
    aoc_prepare_day(${_year} ${_day} ${_refresh})
endif()
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${CMAKE_SOURCE_DIR}/aoc.json")

find_package(Python3 COMPONENTS Interpreter)

add_subdirectory(common/cpp)

file(GLOB day_dirs LIST_DIRECTORIES true "${CMAKE_SOURCE_DIR}/days/*/day*")
list(SORT day_dirs)
foreach(dir IN LISTS day_dirs)
    if(IS_DIRECTORY "${dir}")
        aoc_add_day("${dir}")
    endif()
endforeach()
