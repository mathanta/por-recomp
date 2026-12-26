    {  // once a frame, on the game's thread: start the port menu's queued sounds
        static uint32_t gpr[32];
        static uint32_t lr, ctr;
        static int playing = -1;
        for (;;) {
            if (playing >= 0) {  // back from the game's sound call
                por_sound_done(playing, (int)ctx.gpr[3]);
                for (int i = 0; i < 32; ++i) ctx.gpr[i] = gpr[i];
                ctx.lr = lr, ctx.ctr = ctr, ctx.pc = 0x80014DD8;
                playing = -1;
            }
            int volume;
            const int id = por_sound_next(&volume);
            if (id < 0) break;
            for (int i = 0; i < 32; ++i) gpr[i] = ctx.gpr[i];
            lr = ctx.lr, ctr = ctx.ctr, playing = id;
            ctx.gpr[3] = id, ctx.gpr[4] = 0, ctx.gpr[5] = volume, ctx.gpr[6] = 0x40;  // as the menus call it
            ctx.lr = 0x80014DD8, ctx.pc = 0x800B1E98;
            fn_800B1E98(ctx);
            if (ctx.pc != 0x80014DD8) return;  // paused inside; the game resumes it and comes back here
        }
    }
