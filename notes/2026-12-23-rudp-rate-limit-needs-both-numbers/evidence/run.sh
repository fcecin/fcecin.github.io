#!/bin/bash
# run.sh DIR COMMIT: build probe-rate.cpp with minx at COMMIT, run it, and print its lines.
# DIR must be the name of a new directory. The script clones https://github.com/fcecin/minx into it, and the
# build of minx gets its other parts from the internet. The logs of the build stay in DIR.
set -e
here=$(cd "$(dirname "$0")" && pwd)
mkdir "$1"; cd "$1"
git clone -q https://github.com/fcecin/minx minx
git -C minx checkout -q "$2"
cat > CMakeLists.txt <<END
cmake_minimum_required(VERSION 3.28)
project(probe C CXX)
set(CMAKE_CXX_STANDARD 20)
set(MINX_BUILD_TESTS OFF CACHE BOOL "")
set(MINX_BUILD_EXAMPLES OFF CACHE BOOL "")
add_subdirectory(minx)
add_executable(probe $here/probe-rate.cpp)
target_link_libraries(probe minxlib)
END
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release > configure.log 2>&1
cmake --build build --target probe -j 4 > build.log 2>&1
./build/probe | sed "s/^RATE|/RATE|$(git -C minx rev-parse --short=7 HEAD)|/"
