#pragma once
// por: runs the Anime4K network (movie_net.h) on a movie's brightness plane as an
// encoder task in the frame that draws it.
#include "movie.h"
#include "movie_net.h"
#include <aurora/gfx.hpp>
#include <aurora/texture.hpp>
#include <cstring>
#include <deque>

namespace por {
namespace movie_up {

struct Job { std::shared_ptr<std::vector<uint8_t>> luma; uint32_t w, h; wgpu::Texture out; };
inline Job g_jobs[8];

// Render worker thread.
inline void run(const aurora::gfx::EncoderTaskContext& ctx, const wgpu::CommandEncoder& cmd, const void* payload,
                size_t, void*) {
    int slot;
    std::memcpy(&slot, payload, sizeof(slot));
    static wgpu::ComputePipeline pipelines[std::size(net::Passes)];
    static wgpu::Texture textures[net::Textures];
    static std::vector<uint8_t> rgba;
    static uint32_t w = 0, h = 0;

    if (!pipelines[0])
        for (size_t i = 0; i < std::size(net::Passes); ++i) {
            wgpu::ShaderSourceWGSL source{};
            source.code = net::Passes[i].code;
            wgpu::ShaderModuleDescriptor module{};
            module.nextInChain = &source;
            wgpu::ComputePipelineDescriptor pipeline{};
            pipeline.compute.module = ctx.device.CreateShaderModule(&module);
            pipeline.compute.entryPoint = "main";
            pipelines[i] = ctx.device.CreateComputePipeline(&pipeline);
        }
    if (slot < 0) return;  // warm-up: only build the pipelines
    const Job& job = g_jobs[slot];
    if (w != job.w || h != job.h) {
        w = job.w, h = job.h;
        for (int i = 0; i < net::Textures; ++i) {
            wgpu::TextureDescriptor d{};
            d.usage = wgpu::TextureUsage::TextureBinding |
                      (i ? wgpu::TextureUsage::StorageBinding : wgpu::TextureUsage::CopyDst);
            d.size = {w, h, 1};
            d.format = i ? wgpu::TextureFormat::RGBA16Float : wgpu::TextureFormat::RGBA8Unorm;
            textures[i] = ctx.device.CreateTexture(&d);
        }
    }

    rgba.resize((size_t)w * h * 4);
    for (size_t i = 0; i < (size_t)w * h; ++i) std::memset(rgba.data() + i * 4, (*job.luma)[i], 4);
    wgpu::TexelCopyTextureInfo to{};
    to.texture = textures[0];
    wgpu::TexelCopyBufferLayout layout{};
    layout.bytesPerRow = w * 4;
    layout.rowsPerImage = h;
    const wgpu::Extent3D size{w, h, 1};
    ctx.queue.WriteTexture(&to, rgba.data(), rgba.size(), &layout, &size);

    wgpu::ComputePassEncoder pass = cmd.BeginComputePass();
    for (size_t i = 0; i < std::size(net::Passes); ++i) {
        const net::Pass& p = net::Passes[i];
        wgpu::BindGroupEntry entries[17]{};
        for (int n = 0; n < p.inputs; ++n) {
            entries[n].binding = n;
            entries[n].textureView = textures[p.in[n]].CreateView();
        }
        entries[p.inputs].binding = p.inputs;
        entries[p.inputs].textureView = (p.out < 0 ? job.out : textures[p.out]).CreateView();
        wgpu::BindGroupDescriptor group{};
        group.layout = pipelines[i].GetBindGroupLayout(0);
        group.entryCount = p.inputs + 1;
        group.entries = entries;
        pass.SetPipeline(pipelines[i]);
        pass.SetBindGroup(0, ctx.device.CreateBindGroup(&group));
        const uint32_t scale = p.out < 0 ? 2 : 1;
        pass.DispatchWorkgroups((w * scale + 7) / 8, (h * scale + 7) / 8);
    }
    pass.End();
}

}  // namespace movie_up

inline aurora::gfx::EncoderTaskId movieTask() {
    static const auto task = aurora::gfx::register_encoder_task_type({.label = "por movie", .callback = movie_up::run});
    return task;
}

// Builds the network's pipelines before the first movie, which would otherwise stall.
inline void warmMovie() {
    static bool warm = false;
    const int none = -1;
    if (!warm) warm = aurora::gfx::push_encoder_task(movieTask(), &none, sizeof(none));
}

// Drawing thread, between aurora_begin_frame and the frame's draws. The last few
// pictures stay registered while queued frames may still use them.
inline void showMovie(const MoviePicture& picture) {
    static std::deque<std::pair<aurora::texture::ReplacementRegistration, const void*>> shown;
    static const void* lastLuma = nullptr;
    static int slot = 0;
    if (lastLuma == picture.luma.get()) return;
    while (shown.size() >= 3) {
        aurora::texture::unregister_replacement(shown.front().first);
        shown.pop_front();
    }
    slot = (slot + 1) % (int)std::size(movie_up::g_jobs);
    movie_up::Job& job = movie_up::g_jobs[slot];
    job = {picture.luma, picture.w, picture.h, {}};
    const auto registration = aurora::texture::register_storage_replacement(
        aurora::texture::TexturePointerKey{picture.key}, picture.w * 2, picture.h * 2, job.out, {.priority = 10});
    shown.emplace_back(registration, picture.key);
    if (aurora::gfx::push_encoder_task(movieTask(), &slot, sizeof(slot))) lastLuma = picture.luma.get();
    else std::printf("[movie] no render pass for the upscaler\n");
}

}  // namespace por
