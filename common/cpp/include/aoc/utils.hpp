#pragma once
// Shared Advent of Code helpers (header-only).

#include <array>
#include <cctype>
#include <chrono>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <functional>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <string_view>
#include <vector>

namespace aoc {

using i64 = std::int64_t;
using u64 = std::uint64_t;

// ---------------------------------------------------------------- input

inline std::string read_file(const std::filesystem::path& path) {
    std::ifstream in(path, std::ios::binary);
    if (!in) throw std::runtime_error("cannot open " + path.string());
    std::ostringstream ss;
    ss << in.rdbuf();
    std::string s = ss.str();
    std::erase(s, '\r');
    return s;
}

// No arg -> <day_dir>/input.txt ; "ex"/"example" -> <day_dir>/example.txt ; anything else -> that path.
inline std::filesystem::path input_path(int argc, char** argv, const std::filesystem::path& day_dir) {
    if (argc > 1) {
        std::string_view arg = argv[1];
        if (arg == "ex" || arg == "example") return day_dir / "example.txt";
        return arg;
    }
    return day_dir / "input.txt";
}

inline std::string read_input(int argc, char** argv, const std::filesystem::path& day_dir) {
    return read_file(input_path(argc, argv, day_dir));
}

// ---------------------------------------------------------------- strings

inline std::string_view trim(std::string_view s) {
    const auto ws = " \t\r\n";
    const auto b = s.find_first_not_of(ws);
    if (b == std::string_view::npos) return {};
    return s.substr(b, s.find_last_not_of(ws) - b + 1);
}

// Splits on `delim`; keeps empty pieces.
inline std::vector<std::string> split(std::string_view s, std::string_view delim) {
    std::vector<std::string> out;
    size_t start = 0;
    while (true) {
        const size_t pos = s.find(delim, start);
        out.emplace_back(s.substr(start, pos - start));
        if (pos == std::string_view::npos) break;
        start = pos + delim.size();
    }
    return out;
}

// Lines without the trailing empty line.
inline std::vector<std::string> lines(std::string_view s) {
    auto out = split(s, "\n");
    while (!out.empty() && out.back().empty()) out.pop_back();
    return out;
}

// Blocks separated by blank lines.
inline std::vector<std::string> blocks(std::string_view s) {
    auto out = split(trim(s), "\n\n");
    return out;
}

// Every (optionally negative) integer in the string.
template <typename T = i64>
std::vector<T> ints(std::string_view s, bool allow_negative = true) {
    std::vector<T> out;
    for (size_t i = 0; i < s.size();) {
        const bool neg = allow_negative && s[i] == '-' && i + 1 < s.size() && std::isdigit(static_cast<unsigned char>(s[i + 1]));
        if (neg || std::isdigit(static_cast<unsigned char>(s[i]))) {
            size_t j = i + (neg ? 1 : 0);
            T v = 0;
            while (j < s.size() && std::isdigit(static_cast<unsigned char>(s[j]))) v = v * 10 + (s[j++] - '0');
            out.push_back(neg ? -v : v);
            i = j;
        } else {
            ++i;
        }
    }
    return out;
}

// ---------------------------------------------------------------- grid

struct Vec2 {
    i64 x = 0, y = 0;
    constexpr Vec2 operator+(Vec2 o) const { return {x + o.x, y + o.y}; }
    constexpr Vec2 operator-(Vec2 o) const { return {x - o.x, y - o.y}; }
    constexpr Vec2 operator*(i64 k) const { return {x * k, y * k}; }
    constexpr Vec2& operator+=(Vec2 o) { x += o.x; y += o.y; return *this; }
    constexpr auto operator<=>(const Vec2&) const = default;
    constexpr Vec2 rot_cw() const { return {-y, x}; }   // y grows downward
    constexpr Vec2 rot_ccw() const { return {y, -x}; }
    constexpr i64 manhattan() const { return (x < 0 ? -x : x) + (y < 0 ? -y : y); }
};

inline constexpr std::array<Vec2, 4> DIRS4{{{0, -1}, {1, 0}, {0, 1}, {-1, 0}}};  // N E S W
inline constexpr std::array<Vec2, 8> DIRS8{{{0, -1}, {1, -1}, {1, 0}, {1, 1}, {0, 1}, {-1, 1}, {-1, 0}, {-1, -1}}};

struct Grid {
    std::vector<std::string> rows;

    Grid() = default;
    explicit Grid(std::vector<std::string> r) : rows(std::move(r)) {}
    static Grid parse(std::string_view s) { return Grid(lines(s)); }

    i64 width() const { return rows.empty() ? 0 : static_cast<i64>(rows[0].size()); }
    i64 height() const { return static_cast<i64>(rows.size()); }
    bool in_bounds(Vec2 p) const { return p.y >= 0 && p.y < height() && p.x >= 0 && p.x < static_cast<i64>(rows[p.y].size()); }
    char& operator[](Vec2 p) { return rows[p.y][p.x]; }
    char operator[](Vec2 p) const { return rows[p.y][p.x]; }
    char get(Vec2 p, char fallback = '\0') const { return in_bounds(p) ? (*this)[p] : fallback; }

    Vec2 find(char c) const {
        for (i64 y = 0; y < height(); ++y)
            if (auto x = rows[y].find(c); x != std::string::npos) return {static_cast<i64>(x), y};
        return {-1, -1};
    }

    template <typename F>
    void for_each(F&& f) const {
        for (i64 y = 0; y < height(); ++y)
            for (i64 x = 0; x < static_cast<i64>(rows[y].size()); ++x) f(Vec2{x, y}, rows[y][x]);
    }
};

// ---------------------------------------------------------------- running

template <typename F>
void run(std::string_view label, F&& f) {
    const auto t0 = std::chrono::steady_clock::now();
    const auto result = f();
    const auto t1 = std::chrono::steady_clock::now();
    const double ms = std::chrono::duration<double, std::milli>(t1 - t0).count();
    std::cout << "[C++] " << label << ": " << result << "  (" << ms << " ms)\n";
}

}  // namespace aoc

template <>
struct std::hash<aoc::Vec2> {
    size_t operator()(const aoc::Vec2& v) const noexcept {
        return std::hash<aoc::u64>{}(static_cast<aoc::u64>(v.x) * 0x9E3779B97F4A7C15ULL ^ static_cast<aoc::u64>(v.y));
    }
};
