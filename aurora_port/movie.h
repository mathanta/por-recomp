#pragma once
// por: HD movies. The game decodes each movie frame itself; its brightness plane is
// upscaled 2x on the GPU as it plays (movie_up.h). Color stays the game's.
#define STB_IMAGE_STATIC
#define STB_IMAGE_IMPLEMENTATION
#define STBI_ONLY_PNG  // por_bind.h
#include "stb_image.h"
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <memory>
#include <vector>

namespace por {

// One movie plane: the draw stream names it by `key`; `luma` is its w x h pixels in rows.
struct MoviePicture {
    const void* key = nullptr;
    std::shared_ptr<std::vector<uint8_t>> luma;
    uint32_t w = 0, h = 0;
};

}  // namespace por
