// Exhaustive row check independent of run lengths and reflections.
// Compile with g++ -O3 -std=c++17 single.cpp -o single
#include <algorithm>
#include <cstdint>
#include <iostream>
#include <string>

int main(int argc, char** argv) {
    if (argc != 5) return 2;
    const int v = std::stoi(argv[1]), k = std::stoi(argv[2]);
    const int c = std::stoi(argv[3]), s = std::stoi(argv[4]);
    if (v < 5 || v > 32 || k < 2 || k >= v || c < 0 || c > k ||
        (s != -1 && s != 1) || k*(k-1) != c*(v-1)+2*s) return 2;
    // Rotation lets us fix the leading bit. Visit every choice for the remaining k-1.
    std::uint64_t total = 0, survived = 0;
    std::string rest(v-1, '0');
    std::fill(rest.end()-(k-1), rest.end(), '1');
    do {
        ++total;
        std::uint64_t word = 1;
        for (int j = 0; j < v-1; ++j) word = 2*word + (rest[j] == '1');
        bool pass = true;
        for (int h = 1; h < v; ++h) {
            const auto shifted = (word >> h) | (word << (v-h));
            if (__builtin_popcountll(word & shifted) != c + ((h == 1 || h == v-1) ? s : 0)) {
                pass = false;
                break;
            }
        }
        survived += pass;
    } while (std::next_permutation(rest.begin(), rest.end()));
    std::cout << v << ' ' << k << ' ' << total << ' ' << survived << '\n';
}
