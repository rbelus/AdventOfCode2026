# Advent of Code helpers: day scaffolding, input/puzzle fetching, targets.
# Layout: days/<year>/dayNN/   (any year from 2015; 25 days before 2025, 12 days since)
#
# Network policy: every request goes through an explicit `cmake ... -DDAY=N [-DYEAR=Y]`.
#   - Per day, at most one request for input.txt and one for puzzle.html, then cached forever.
#   - DAY / YEAR / AOC_REFRESH_PUZZLE are removed from the cache before anything runs,
#     so later re-configures never touch the network.
#   - No request before the puzzle unlocks (midnight EST = 05:00 UTC).
#   - No automatic retry on failure.
#   - Only `-DDAY=N -DAOC_REFRESH_PUZZLE=ON` re-downloads puzzle.html (1 request), e.g. to get
#     part 2's text after solving part 1. The input is never re-downloaded.

# ------------------------------------------------------------------ config (aoc.json)
file(READ "${CMAKE_CURRENT_LIST_DIR}/../aoc.json" AOC_CONFIG_JSON)
string(JSON AOC_DEFAULT_YEAR GET "${AOC_CONFIG_JSON}" default_year)
set(AOC_FIRST_YEAR 2015)

# File extensions of active (non-planned) languages; each needs cmake/templates/day<ext>.in
set(AOC_LANG_EXTS)
string(JSON _n LENGTH "${AOC_CONFIG_JSON}" languages)
if(_n GREATER 0)
    math(EXPR _last "${_n} - 1")
    foreach(_i RANGE ${_last})
        string(JSON _ext GET "${AOC_CONFIG_JSON}" languages ${_i} ext)
        string(JSON _planned ERROR_VARIABLE _err GET "${AOC_CONFIG_JSON}" languages ${_i} planned)
        if(NOT _planned)
            list(APPEND AOC_LANG_EXTS "${_ext}")
        endif()
    endforeach()
endif()

set(AOC_BASE_URL "https://adventofcode.com" CACHE STRING "AoC base URL (override only for offline testing)")
set(AOC_USER_AGENT "AdventOfCode cmake input fetcher (one request per file, cached)"
    CACHE STRING "User-Agent sent to adventofcode.com (AoC asks for contact info here)")
mark_as_advanced(AOC_BASE_URL AOC_USER_AGENT)

set(AOC_TEMPLATE_DIR "${CMAKE_CURRENT_LIST_DIR}/templates")

# Same rule as tools/dashboard/model.py: days_in_year()
function(aoc_days_in_year year out_var)
    if(year LESS 2025)
        set(${out_var} 25 PARENT_SCOPE)
    else()
        set(${out_var} 12 PARENT_SCOPE)
    endif()
endfunction()

function(_aoc_day_name day out_name)
    if(day LESS 10)
        set(${out_name} "day0${day}" PARENT_SCOPE)
    else()
        set(${out_name} "day${day}" PARENT_SCOPE)
    endif()
endfunction()

function(_aoc_read_session out_var)
    set(session "$ENV{AOC_SESSION}")
    if(session STREQUAL "" AND EXISTS "${CMAKE_SOURCE_DIR}/.aoc_session")
        file(READ "${CMAKE_SOURCE_DIR}/.aoc_session" session)
    endif()
    string(STRIP "${session}" session)
    string(REGEX REPLACE "^session=" "" session "${session}")
    set(${out_var} "${session}" PARENT_SCOPE)
endfunction()

# Puzzles unlock at 00:00 EST (UTC-5) on Dec `day` of `year`.
function(_aoc_is_unlocked year day out_var)
    if(day LESS 10)
        set(dd "0${day}")
    else()
        set(dd "${day}")
    endif()
    string(TIMESTAMP now "%Y%m%d%H%M" UTC)
    if(now STRLESS "${year}12${dd}0500")
        message(WARNING "[aoc] ${year} day ${day} is not unlocked yet (unlocks ${year}-12-${dd} 05:00 UTC). No request made.")
        set(${out_var} FALSE PARENT_SCOPE)
    else()
        set(${out_var} TRUE PARENT_SCOPE)
    endif()
endfunction()

# Exactly one HTTP request. Writes `dest` only on success (atomic rename).
function(_aoc_download what label url dest)
    _aoc_read_session(session)
    if(session STREQUAL "")
        message(WARNING "[aoc] No session cookie: put it in .aoc_session or set AOC_SESSION. No request made.")
        return()
    endif()
    set(tmp "${dest}.part")
    message(STATUS "[aoc] ${label}: fetching ${what} (single request) from ${url}")
    file(DOWNLOAD "${url}" "${tmp}"
        HTTPHEADER "Cookie: session=${session}"
        HTTPHEADER "User-Agent: ${AOC_USER_AGENT}"
        TLS_VERIFY ON
        TIMEOUT 30
        STATUS status)
    list(GET status 0 code)
    if(code EQUAL 0)
        file(RENAME "${tmp}" "${dest}")
        message(STATUS "[aoc] ${label}: ${what} saved to ${dest}")
    else()
        file(REMOVE "${tmp}")
        message(WARNING "[aoc] ${label}: ${what} download failed (${status}). Not retrying. "
                        "Check your cookie, then re-run the prepare command to try once more.")
    endif()
endfunction()

# Downloads the input into `dest` unless it already exists.
function(aoc_fetch_input year day dest)
    if(EXISTS "${dest}")
        message(STATUS "[aoc] ${year} day ${day}: input already cached, no request made.")
        return()
    endif()
    _aoc_is_unlocked(${year} ${day} unlocked)
    if(unlocked)
        _aoc_download("input" "${year} day ${day}" "${AOC_BASE_URL}/${year}/day/${day}/input" "${dest}")
    endif()
endfunction()

# Downloads the puzzle page into `dest` unless cached (or `refresh` is true).
function(aoc_fetch_puzzle year day dest refresh)
    if(EXISTS "${dest}" AND NOT refresh)
        message(STATUS "[aoc] ${year} day ${day}: puzzle page already cached, no request made.")
        return()
    endif()
    _aoc_is_unlocked(${year} ${day} unlocked)
    if(unlocked)
        _aoc_download("puzzle page" "${year} day ${day}" "${AOC_BASE_URL}/${year}/day/${day}" "${dest}")
    endif()
endfunction()

# Creates days/<year>/dayNN/ from templates (never overwrites) and fetches input + puzzle page.
function(aoc_prepare_day year day refresh_puzzle)
    string(TIMESTAMP this_year "%Y" UTC)
    if(NOT year MATCHES "^[0-9]+$" OR year LESS AOC_FIRST_YEAR OR year GREATER this_year)
        message(FATAL_ERROR "[aoc] YEAR must be between ${AOC_FIRST_YEAR} and ${this_year}, got '${year}'")
    endif()
    aoc_days_in_year(${year} ndays)
    if(NOT day MATCHES "^[0-9]+$" OR day LESS 1 OR day GREATER ndays)
        message(FATAL_ERROR "[aoc] DAY must be between 1 and ${ndays} for ${year}, got '${day}'")
    endif()
    math(EXPR day "${day}")  # strip leading zeros
    _aoc_day_name(${day} name)
    set(dir "${CMAKE_SOURCE_DIR}/days/${year}/${name}")
    file(MAKE_DIRECTORY "${dir}")

    # Template variables
    set(AOC_YEAR ${year})
    set(DAY_NUM ${day})
    set(DAY_NAME ${name})
    foreach(ext IN LISTS AOC_LANG_EXTS)
        set(tpl "${AOC_TEMPLATE_DIR}/day${ext}.in")
        set(out "${dir}/${name}${ext}")
        if(NOT EXISTS "${tpl}")
            message(WARNING "[aoc] No template ${tpl}, skipping ${ext}")
        elseif(NOT EXISTS "${out}")
            configure_file("${tpl}" "${out}" @ONLY)
            message(STATUS "[aoc] Created ${out}")
        endif()
    endforeach()
    if(NOT EXISTS "${dir}/example.txt")
        file(WRITE "${dir}/example.txt" "")
    endif()

    aoc_fetch_input(${year} ${day} "${dir}/input.txt")
    aoc_fetch_puzzle(${year} ${day} "${dir}/puzzle.html" ${refresh_puzzle})
endfunction()

# Adds build/run targets for an existing days/<year>/dayNN directory.
#   aoc<year>_dayNN          C++ executable
#   run_aoc<year>_dayNN_cpp  build + run C++ on input.txt
#   run_aoc<year>_dayNN_py   run Python on input.txt
#   run_aoc<year>_dayNN      both
function(aoc_add_day dir)
    get_filename_component(name "${dir}" NAME)
    get_filename_component(year_dir "${dir}" DIRECTORY)
    get_filename_component(year "${year_dir}" NAME)
    set(target "aoc${year}_${name}")
    set(cpp "${dir}/${name}.cpp")
    set(py "${dir}/${name}.py")

    set(run_deps)
    if(EXISTS "${cpp}")
        add_executable(${target} "${cpp}")
        target_link_libraries(${target} PRIVATE aoc_utils)
        target_compile_definitions(${target} PRIVATE AOC_DAY_DIR="${dir}")
        set_target_properties(${target} PROPERTIES FOLDER "days/${year}")
        add_custom_target(run_${target}_cpp
            COMMAND $<TARGET_FILE:${target}>
            DEPENDS ${target}
            WORKING_DIRECTORY "${dir}"
            USES_TERMINAL)
        list(APPEND run_deps run_${target}_cpp)
    endif()
    if(EXISTS "${py}" AND Python3_Interpreter_FOUND)
        add_custom_target(run_${target}_py
            COMMAND "${Python3_EXECUTABLE}" "${py}"
            WORKING_DIRECTORY "${dir}"
            USES_TERMINAL)
        if(run_deps)
            add_dependencies(run_${target}_py ${run_deps})  # keep output ordered: C++ then Python
        endif()
        list(APPEND run_deps run_${target}_py)
    endif()
    if(run_deps)
        add_custom_target(run_${target} DEPENDS ${run_deps})
    endif()
endfunction()
