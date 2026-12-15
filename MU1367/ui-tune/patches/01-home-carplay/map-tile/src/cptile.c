/* SPDX-License-Identifier: GPL-3.0-or-later
 * cptile: MU1367 home-tile renderer (UI-tuning patch 1b). Started by the
 * UI-tuning HMI patch while CarPlay streams the cluster map; see ../README.md.
 *
 * Reads the CarPlay AltScreen (instrument-cluster) H.264 stream from the ring
 * CarPlay Maps' AirPlay hook already writes (/ramdisk/carplay-alt-ring.bin),
 * strictly read-only, and decodes it with a second NvSS instance. Decoded
 * surfaces are caught at NvMediaVideoMixerRender, which this executable
 * exports so libnvss_video.so binds to it (link with -E). The mixer is never
 * bound to a display: on the car the YUV overlay is already taken
 * ("Unable to Create YUV Display"), so BindOutput/UnbindOutput/MixerRender are
 * replaced here and each surface is copied, then handed straight back to NvSS
 * through the release list (layout checked in libnvss_video.so K4525).
 *
 *   cptile decode <seconds> <variant>  decode only; display untouched
 *   cptile show   <seconds> <variant>  also draw into the home big tile
 *   cptile show   0 <variant>          same, until the HMI leaves home or the
 *                                      stream stalls for 3 s (installed use)
 *                                      exits 7 at once if the ring has not
 *                                      moved within 1 s (no window touched)
 *
 * variant: annexb0|annexb1|avcc0|avcc1 = bitstream format + append_markers.
 *
 * Safety: starts only on the home screen (display 0 context 1); stops within
 * ~0.5 s once the HMI leaves it, so the stock CarPlay decoder is never
 * contended for long; never writes the ring or the force-IDR marker; show mode
 * restores context 1 only if its own context 96 is still active.
 */
#include <EGL/egl.h>
#include <GLES2/gl2.h>
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <signal.h>
#include <spawn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/times.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#include "altscreen_frame_protocol.h"

/* EGL/GLES are loaded at run time by the unit's names (libEGL.so,
 * libGLESv2.so): the firmware copies have no section headers to link against,
 * and the SDK's carry .so.1 sonames the unit lacks. Decode mode needs neither. */
#define EGL_FUNCS(X) X(eglGetDisplay) X(eglInitialize) X(eglChooseConfig) X(eglCreateWindowSurface) \
    X(eglCreateContext) X(eglMakeCurrent) X(eglSwapBuffers) X(eglGetError) X(eglTerminate) X(eglDestroyContext) X(eglDestroySurface)
#define GL_FUNCS(X) X(glActiveTexture) X(glBindTexture) X(glTexImage2D) X(glTexSubImage2D) X(glDisable) X(glClear) X(glEnable) \
    X(glScissor) X(glViewport) X(glDrawArrays) X(glUseProgram) X(glGetUniformLocation) X(glUniform1i) \
    X(glGenTextures) X(glTexParameteri) X(glPixelStorei) X(glVertexAttribPointer) X(glEnableVertexAttribArray) \
    X(glClearColor) X(glCreateShader) X(glShaderSource) X(glCompileShader) X(glGetShaderiv) X(glCreateProgram) \
    X(glAttachShader) X(glBindAttribLocation) X(glLinkProgram) X(glGetProgramiv)
#define DECLARE(n) static __typeof__(&n) p_##n;
EGL_FUNCS(DECLARE)
GL_FUNCS(DECLARE)
#define LOAD(n) if (!(p_##n = (__typeof__(p_##n))dlsym(lib, #n))) missing = #n;
static const char *load_gl(void)
{
    const char *missing = NULL;
    void *lib = dlopen("libEGL.so", RTLD_NOW | RTLD_GLOBAL);
    if (!lib) return "libEGL.so";
    EGL_FUNCS(LOAD)
    if (!(lib = dlopen("libGLESv2.so", RTLD_NOW | RTLD_GLOBAL))) return "libGLESv2.so";
    GL_FUNCS(LOAD)
    return missing;
}
#define eglGetDisplay p_eglGetDisplay
#define eglInitialize p_eglInitialize
#define eglChooseConfig p_eglChooseConfig
#define eglCreateWindowSurface p_eglCreateWindowSurface
#define eglCreateContext p_eglCreateContext
#define eglMakeCurrent p_eglMakeCurrent
#define eglSwapBuffers p_eglSwapBuffers
#define eglGetError p_eglGetError
#define eglTerminate p_eglTerminate
#define eglDestroyContext p_eglDestroyContext
#define eglDestroySurface p_eglDestroySurface
#define glActiveTexture p_glActiveTexture
#define glBindTexture p_glBindTexture
#define glTexImage2D p_glTexImage2D
#define glTexSubImage2D p_glTexSubImage2D
#define glDisable p_glDisable
#define glClear p_glClear
#define glEnable p_glEnable
#define glScissor p_glScissor
#define glViewport p_glViewport
#define glDrawArrays p_glDrawArrays
#define glUseProgram p_glUseProgram
#define glGetUniformLocation p_glGetUniformLocation
#define glUniform1i p_glUniform1i
#define glGenTextures p_glGenTextures
#define glTexParameteri p_glTexParameteri
#define glPixelStorei p_glPixelStorei
#define glVertexAttribPointer p_glVertexAttribPointer
#define glEnableVertexAttribArray p_glEnableVertexAttribArray
#define glClearColor p_glClearColor
#define glCreateShader p_glCreateShader
#define glShaderSource p_glShaderSource
#define glCompileShader p_glCompileShader
#define glGetShaderiv p_glGetShaderiv
#define glCreateProgram p_glCreateProgram
#define glAttachShader p_glAttachShader
#define glBindAttribLocation p_glBindAttribLocation
#define glLinkProgram p_glLinkProgram
#define glGetProgramiv p_glGetProgramiv

#define TILE_X 20
#define TILE_Y 75
#define TILE_W 855
#define TILE_H 545
#define SCREEN_W 1280
#define SCREEN_H 640
#define HOME_CONTEXT 1
#define TILE_CONTEXT 96
#define TILE_DISPLAYABLE 77 /* two digits only: KD keeps the first two */
#define MAX_W 1280
#define MAX_H 720
#define DMDT "/eso/bin/apps/dmdt"
#define DMDT_SHIM "/mnt/app/carplaymaps/libcpvc-dmdt-query.so"

typedef int32_t NvSSStatus;
typedef struct { uint32_t output_device, reserved_04; uint8_t priority, visible, layer_id, reserved_0b;
                 uint32_t queue_depth, reserved_10, reserved_14; } NvSSVideoOpenParams;
typedef struct { uint32_t width, height; float fps; } NvSSVideoStreamParams;
typedef struct { uint8_t *data; uint32_t size; uint64_t pts; uint8_t append_markers, reserved[3]; } NvSSVideoAccessUnit;
typedef struct { uint32_t luma_width, luma_height; uint8_t *y; uint32_t pitch_y; uint8_t *u;
                 uint32_t pitch_u; uint8_t *v; uint32_t pitch_v; } SurfaceMap;
typedef struct { uint32_t picture_structure; void *next, *current, *previous, *previous2, *src_rect, *dst_rect; } VideoDesc;

static NvSSStatus (*nv_open)(void **, const NvSSVideoOpenParams *);
static NvSSStatus (*nv_configure)(void *, const NvSSVideoStreamParams *);
static NvSSStatus (*nv_decode)(void *, const NvSSVideoAccessUnit *, uint32_t);
static NvSSStatus (*nv_close)(void *);
static int32_t (*surf_lock)(void *, SurfaceMap *);
static void (*surf_unlock)(void *);

static volatile sig_atomic_t g_run = 1;
static pthread_mutex_t g_mx = PTHREAD_MUTEX_INITIALIZER;
static uint8_t *g_yuv; /* latest frame, planar I420, g_w x g_h */
static uint32_t g_w, g_h;
static uint64_t g_seq, g_mixer_calls, g_lock_fail;

static uint64_t now_us(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint64_t)ts.tv_sec * 1000000ULL + (uint64_t)ts.tv_nsec / 1000ULL;
}
static void on_signal(int s) { (void)s; g_run = 0; }

/* ---- decoded-surface capture (called by libnvss_video.so) ---- */
int32_t NvMediaVideoMixerBindOutput(void *mixer, void *output, uint32_t mask) { return 0; }
int32_t NvMediaVideoMixerUnbindOutput(void *mixer, void *output, void **release)
{
    if (release) release[0] = NULL; /* nothing held: every surface is released at render */
    return 0;
}
/* release: NULL-terminated list NvSS walks to recycle surfaces (9 slots at the call site). */
int32_t NvMediaVideoMixerRender(void *mixer, uint32_t output, void *bg, void *video, void *a4,
                                void *a5, void *a6, void **release, void *a8)
{
    VideoDesc *desc = (VideoDesc *)video;
    SurfaceMap m;
    const int32_t status = 0;
    __sync_fetch_and_add(&g_mixer_calls, 1);
    if (release) { release[0] = desc ? desc->current : NULL; release[1] = NULL; }
    if (!desc || !desc->current || !surf_lock || !surf_unlock) return status;
    memset(&m, 0, sizeof(m));
    if (surf_lock(desc->current, &m) != 0) { __sync_fetch_and_add(&g_lock_fail, 1); return status; }
    if (m.y && m.u && m.v && m.luma_width >= 320 && m.luma_width <= MAX_W && m.luma_height >= 240 &&
        m.luma_height <= MAX_H && m.pitch_y >= m.luma_width && m.pitch_u >= (m.luma_width + 1) / 2 &&
        m.pitch_v >= (m.luma_width + 1) / 2) {
        uint32_t w = m.luma_width, h = m.luma_height, cw = (w + 1) / 2, ch = (h + 1) / 2, r;
        uint8_t *d;
        pthread_mutex_lock(&g_mx);
        d = g_yuv;
        for (r = 0; r < h; ++r) memcpy(d + (size_t)r * w, m.y + (size_t)r * m.pitch_y, w);
        d += (size_t)w * h;
        for (r = 0; r < ch; ++r) memcpy(d + (size_t)r * cw, m.u + (size_t)r * m.pitch_u, cw);
        d += (size_t)cw * ch;
        for (r = 0; r < ch; ++r) memcpy(d + (size_t)r * cw, m.v + (size_t)r * m.pitch_v, cw);
        g_w = w; g_h = h; ++g_seq;
        pthread_mutex_unlock(&g_mx);
    }
    surf_unlock(desc->current);
    return status;
}

/* ---- dmdt (the query shim only goes into the short-lived dmdt child) ---- */
static int dmdt(char *const argv[], char *out, size_t cap)
{
    char *env_q[] = {"LD_PRELOAD=" DMDT_SHIM, "LD_LIBRARY_PATH=/lib:/eso/lib", "IPL_CONFIG_DIR=/etc/eso/production", NULL};
    char *env_c[] = {"LD_LIBRARY_PATH=/lib:/eso/lib", "IPL_CONFIG_DIR=/etc/eso/production", NULL};
    posix_spawn_file_actions_t fa;
    int p[2] = {-1, -1}, st = 0, done = 0, eof = !out;
    size_t used = 0;
    uint64_t deadline;
    pid_t pid;
    if (out && pipe(p) != 0) return -1;
    posix_spawn_file_actions_init(&fa);
    if (out) {
        posix_spawn_file_actions_addclose(&fa, p[0]);
        posix_spawn_file_actions_adddup2(&fa, p[1], STDOUT_FILENO);
        posix_spawn_file_actions_addclose(&fa, p[1]);
    }
    st = posix_spawn(&pid, DMDT, &fa, NULL, argv, out ? env_q : env_c);
    posix_spawn_file_actions_destroy(&fa);
    if (out) close(p[1]);
    if (st != 0) { if (out) close(p[0]); return -1; }
    if (out) fcntl(p[0], F_SETFL, O_NONBLOCK);
    deadline = now_us() + 2000000ULL;
    while (now_us() < deadline && (!done || !eof)) {
        if (out && !eof) {
            ssize_t n = read(p[0], out + used, cap - 1 - used);
            if (n > 0) used += (size_t)n;
            else if (n == 0 || used == cap - 1) eof = 1;
            else if (errno != EAGAIN && errno != EINTR) eof = 1;
        }
        if (!done) done = waitpid(pid, &st, WNOHANG) == pid;
        if (!done || !eof) usleep(10000);
    }
    if (out) { close(p[0]); out[used] = 0; }
    if (!done) { kill(pid, SIGKILL); waitpid(pid, &st, 0); return -1; }
    return WIFEXITED(st) ? WEXITSTATUS(st) : -1;
}

/* Context id on display 0, or -1. */
/* The ring's write_sequence moves within 1 s. Read through mmap, like the
 * decoder: the Java starter's plain read() never saw it move (P1a-6). */
static int ring_moving(void)
{
    AltFrameRing *ring;
    uint32_t seq;
    uint64_t until;
    int moved = 0, fd = open(ALT_FRAME_RING_PATH, O_RDONLY);
    if (fd < 0) return 0;
    ring = (AltFrameRing *)mmap(NULL, sizeof(*ring), PROT_READ, MAP_SHARED, fd, 0);
    close(fd);
    if (ring == MAP_FAILED) return 0;
    if (ring->magic == ALT_FRAME_RING_MAGIC && ring->version == ALT_FRAME_RING_VERSION) {
        seq = ring->write_sequence;
        for (until = now_us() + 1000000ULL; !moved && now_us() < until; usleep(50000)) {
            __sync_synchronize();
            moved = ring->write_sequence != seq;
        }
    }
    munmap(ring, sizeof(*ring));
    return moved;
}

static int display0_context(void)
{
    static char text[8192];
    char *argv[] = {"dmdt", "gs", NULL};
    const char *d, *c;
    if (dmdt(argv, text, sizeof(text)) != 0) return -1;
    d = strstr(text, "display 0:");
    c = d ? strstr(d, "context id:") : NULL;
    return c ? atoi(c + 11) : -1;
}

/* A dmdt query is a process spawn (up to 2 s): poll it here, never on the draw loop. */
static pthread_mutex_t g_ctx_mx = PTHREAD_MUTEX_INITIALIZER;
static int g_ctx = -1;
static uint64_t g_ctx_at; /* when the query behind g_ctx started */
static void *context_thread(void *unused)
{
    while (g_run) {
        uint64_t t = now_us();
        int c = display0_context();
        pthread_mutex_lock(&g_ctx_mx); g_ctx = c; g_ctx_at = t; pthread_mutex_unlock(&g_ctx_mx);
        usleep(500000);
    }
    return NULL;
}

static int displayable_known(unsigned id)
{
    static char text[8192];
    char *argv[] = {"dmdt", "gd", NULL};
    const char *line = text;
    if (dmdt(argv, text, sizeof(text)) != 0 || !strstr(text, "displaymanager knows")) return -1;
    while (line && *line) {
        unsigned v;
        if (sscanf(line, " %u", &v) == 1 && v == id) return 1;
        line = strchr(line, '\n');
        if (line) ++line;
    }
    return 0;
}

static int switch_display0(int ctx)
{
    char n[12];
    char *argv[] = {"dmdt", "sc", "0", n, NULL};
    snprintf(n, sizeof(n), "%d", ctx);
    return dmdt(argv, NULL, 0);
}

/* ---- H.264: avcC config + length-prefixed access units from the ring ---- */
static uint8_t g_sps[256], g_pps[256];
static uint32_t g_sps_n, g_pps_n, g_len_size;

static int parse_avcc(const uint8_t *d, uint32_t n)
{
    uint32_t off = 6, len;
    if (n < 8 || d[0] != 1 || (d[5] & 0x1f) < 1) return -1;
    len = ((uint32_t)d[off] << 8) | d[off + 1];
    if (len == 0 || len > sizeof(g_sps) || off + 2 + len + 3 > n) return -1;
    memcpy(g_sps, d + off + 2, len); g_sps_n = len; off += 2 + len; /* first SPS only */
    if (d[off] < 1) return -1;
    ++off;
    len = ((uint32_t)d[off] << 8) | d[off + 1];
    if (len == 0 || len > sizeof(g_pps) || off + 2 + len > n) return -1;
    memcpy(g_pps, d + off + 2, len); g_pps_n = len;
    g_len_size = (d[4] & 3u) + 1u;
    return 0;
}

/* Builds the access unit for the chosen format into out; returns its size, 0 on error. */
static uint32_t build_au(int annexb, int key, const uint8_t *d, uint32_t n, uint8_t *out, uint32_t cap)
{
    static const uint8_t sc[4] = {0, 0, 0, 1};
    uint32_t o = 0, i = 0;
    if (key) { /* parameter sets in front of every IDR, in the same framing */
        const uint8_t *ps[2] = {g_sps, g_pps};
        uint32_t pn[2] = {g_sps_n, g_pps_n}, k;
        for (k = 0; k < 2; ++k) {
            if (o + 4 + pn[k] > cap) return 0;
            if (annexb) memcpy(out + o, sc, 4);
            else { out[o] = 0; out[o + 1] = 0; out[o + 2] = (uint8_t)(pn[k] >> 8); out[o + 3] = (uint8_t)pn[k]; }
            memcpy(out + o + 4, ps[k], pn[k]); o += 4 + pn[k];
        }
    }
    while (i + g_len_size <= n) {
        uint32_t len = 0, k;
        for (k = 0; k < g_len_size; ++k) len = (len << 8) | d[i + k];
        i += g_len_size;
        if (len == 0 || i + len > n || o + 4 + len > cap) return 0;
        if (annexb) memcpy(out + o, sc, 4);
        else { out[o] = (uint8_t)(len >> 24); out[o + 1] = (uint8_t)(len >> 16); out[o + 2] = (uint8_t)(len >> 8); out[o + 3] = (uint8_t)len; }
        memcpy(out + o + 4, d + i, len); o += 4 + len; i += len;
    }
    return i == n ? o : 0;
}

typedef struct { int annexb, markers; uint64_t deadline; } DecodeArgs;
static uint64_t g_submitted, g_decode_err, g_overruns, g_configs;
static NvSSStatus g_last_status;

static void *decode_thread(void *opaque)
{
    DecodeArgs *a = (DecodeArgs *)opaque;
    AltFrameRing *ring;
    uint8_t *msg = malloc(ALT_FRAME_RING_SLOT_DATA_MAX), *au = malloc(ALT_FRAME_RING_SLOT_DATA_MAX + 1024);
    void *dec = NULL;
    uint32_t next, gen, seen;
    uint64_t moved;
    int fd = open(ALT_FRAME_RING_PATH, O_RDONLY), have_key = 0;
    if (fd < 0 || !msg || !au) { fprintf(stderr, "cptile: ring open failed errno=%d\n", errno); goto out; }
    ring = (AltFrameRing *)mmap(NULL, sizeof(*ring), PROT_READ, MAP_SHARED, fd, 0);
    close(fd);
    if (ring == MAP_FAILED || ring->magic != ALT_FRAME_RING_MAGIC || ring->version != ALT_FRAME_RING_VERSION) {
        fprintf(stderr, "cptile: ring not live (is CarPlay connected, cluster in map mode?)\n"); goto out;
    }
    gen = ring->generation;
    next = ring->write_sequence + 1; /* live edge: never replay the backlog */
    fprintf(stderr, "cptile: ring generation=%u start=%u\n", gen, next);
    seen = next - 1; moved = now_us();
    while (g_run && now_us() < a->deadline) {
        uint32_t avail;
        __sync_synchronize();
        if (ring->generation != gen) { fprintf(stderr, "cptile: ring generation changed, stopping\n"); break; }
        avail = ring->write_sequence;
        if (avail != seen) { seen = avail; moved = now_us(); }
        else if (now_us() - moved > 3000000ULL) { fprintf(stderr, "cptile: stream stalled 3 s, stopping\n"); break; }
        while (g_run && next <= avail) {
            AltFrameRingSlot *s = &ring->slots[(next - 1) % ALT_FRAME_RING_SLOT_COUNT];
            uint32_t c = s->committed_sequence, size, type, flags;
            uint64_t pts;
            if (c != next) { if (c > next) { g_overruns += c - next; next = c; continue; } break; }
            __sync_synchronize();
            size = s->size; type = s->type; flags = s->flags;
            pts = ((uint64_t)s->media_timestamp_hi << 32 | s->media_timestamp_lo) / 1000ULL;
            if (size == 0 || size > ALT_FRAME_RING_SLOT_DATA_MAX) { ++next; continue; }
            memcpy(msg, s->data, size);
            __sync_synchronize();
            if (s->committed_sequence != next) { ++g_overruns; ++next; continue; } /* overwritten mid-copy */
            ++next;
            if (type == ALT_FRAME_TYPE_CONFIG) {
                if (parse_avcc(msg, size) == 0 && !dec) {
                    NvSSVideoOpenParams op; NvSSVideoStreamParams sp;
                    memset(&op, 0, sizeof(op));
                    op.priority = 100; op.visible = 0; op.layer_id = 3; op.queue_depth = 8;
                    g_last_status = nv_open(&dec, &op);
                    fprintf(stderr, "cptile: NvSSVideoOpen visible=0 status=0x%08x handle=%p\n", (unsigned)g_last_status, dec);
                    if (g_last_status != 0 || !dec) { dec = NULL; goto out; }
                    sp.width = 800; sp.height = 480; sp.fps = 30.0f; /* AltScreen mode logged by carplaymaps-video */
                    g_last_status = nv_configure(dec, &sp);
                    fprintf(stderr, "cptile: NvSSVideoStreamConfigure 800x480 status=0x%08x\n", (unsigned)g_last_status);
                    if (g_last_status != 0) goto out;
                }
                ++g_configs;
            } else if (type == ALT_FRAME_TYPE_VIDEO && dec) {
                int key = (flags & ALT_FRAME_FLAG_KEYFRAME) != 0;
                NvSSVideoAccessUnit u;
                uint32_t n, attempt;
                if (!have_key && !key) continue;
                have_key = 1;
                n = build_au(a->annexb, key, msg, size, au, ALT_FRAME_RING_SLOT_DATA_MAX + 1024);
                if (!n) { ++g_decode_err; continue; }
                memset(&u, 0, sizeof(u));
                u.data = au; u.size = n; u.pts = pts;
                u.append_markers = (uint8_t)a->markers;
                for (attempt = 0; attempt < 4; ++attempt) {
                    g_last_status = nv_decode(dec, &u, 34);
                    if (g_last_status != (NvSSStatus)0x80000006u) break; /* buffer not consumed */
                    usleep(5000);
                }
                if (g_last_status != 0) ++g_decode_err;
                ++g_submitted;
            }
        }
        usleep(2000);
    }
out:
    if (dec) fprintf(stderr, "cptile: NvSSVideoClose status=0x%08x\n", (unsigned)nv_close(dec));
    free(msg); free(au);
    g_run = 0;
    return NULL;
}

/* ---- show mode: GLES window behind the HMI, map drawn only in the tile ---- */
static GLuint shader(GLenum t, const char *src)
{
    GLuint s = glCreateShader(t);
    GLint ok = 0;
    glShaderSource(s, 1, &src, NULL); glCompileShader(s); glGetShaderiv(s, GL_COMPILE_STATUS, &ok);
    return ok ? s : 0;
}

static GLuint yuv_program(void)
{
    static const char *vs = "attribute vec2 p;attribute vec2 t;varying vec2 uv;void main(){gl_Position=vec4(p,0.0,1.0);uv=t;}";
    static const char *fs = "precision mediump float;varying vec2 uv;uniform sampler2D ty,tu,tv;void main(){"
        "float y=1.16438356*(texture2D(ty,uv).r-0.0625);float u=texture2D(tu,uv).r-0.5;float v=texture2D(tv,uv).r-0.5;"
        "gl_FragColor=vec4(y+1.59602678*v,y-0.39176229*u-0.81296764*v,y+2.01723214*u,1.0);}";
    GLuint v = shader(GL_VERTEX_SHADER, vs), f = shader(GL_FRAGMENT_SHADER, fs), p;
    GLint ok = 0;
    if (!v || !f) return 0;
    p = glCreateProgram();
    glAttachShader(p, v); glAttachShader(p, f);
    glBindAttribLocation(p, 0, "p"); glBindAttribLocation(p, 1, "t");
    glLinkProgram(p); glGetProgramiv(p, GL_LINK_STATUS, &ok);
    return ok ? p : 0;
}

int main(int argc, char **argv)
{
    static const GLfloat quad[] = {-1, 1, 0, 0, 1, 1, 1, 0, 1, -1, 1, 1, -1, -1, 0, 1};
    static const EGLint cfg_attr[] = {EGL_SURFACE_TYPE, EGL_WINDOW_BIT, EGL_RED_SIZE, 8, EGL_GREEN_SIZE, 8,
                                      EGL_BLUE_SIZE, 8, EGL_ALPHA_SIZE, 8, EGL_RENDERABLE_TYPE, EGL_OPENGL_ES2_BIT, EGL_NONE};
    static const EGLint ctx_attr[] = {EGL_CONTEXT_CLIENT_VERSION, 2, EGL_NONE};
    const char *mode = argc > 1 ? argv[1] : "", *variant = argc > 3 ? argv[3] : "";
    int show = strcmp(mode, "show") == 0, seconds = argc > 2 ? atoi(argv[2]) : 0, active = 0, result = 1;
    int (*create_window)(EGLDisplay, EGLConfig, int, int, int, EGLNativeWindowType *, int *) = NULL;
    void (*display_init)(int *, int *) = NULL;
    void (*destroy_window)(int) = NULL;
    void *nvss, *nvmedia, *dlib;
    DecodeArgs da;
    pthread_t th;
    struct tms t0, t1;
    clock_t c0, c1;
    EGLDisplay dpy = EGL_NO_DISPLAY;
    EGLSurface surf = EGL_NO_SURFACE;
    EGLContext ctx = EGL_NO_CONTEXT;
    EGLConfig cfg;
    EGLNativeWindowType win;
    EGLint count = 0;
    GLuint prog = 0, tex[3];
    uint64_t drawn = 0, last_seq = 0, since, report = 0, started;
    uint32_t tw = 0, th_ = 0;
    uint8_t *frame = NULL;
    pthread_t cth;
    int kdwin = 0;

    setvbuf(stderr, NULL, _IOLBF, 0);
    if ((!show && strcmp(mode, "decode") != 0) || ((seconds < 5 || seconds > 120) && !(show && seconds == 0)) ||
        (strcmp(variant, "annexb0") && strcmp(variant, "annexb1") && strcmp(variant, "avcc0") && strcmp(variant, "avcc1"))) {
        fprintf(stderr, "usage: cptile decode|show <5-120 s, or 0 for show> annexb0|annexb1|avcc0|avcc1\n");
        return 2;
    }
    da.annexb = variant[0] == 'a' && variant[1] == 'n';
    da.markers = variant[strlen(variant) - 1] == '1';
    signal(SIGINT, on_signal); signal(SIGTERM, on_signal);
    fprintf(stderr, "cptile: mode=%s seconds=%d variant=%s\n", mode, seconds, variant);

    if (display0_context() != HOME_CONTEXT) { fprintf(stderr, "CPTILE_NOT_ON_HOME_SCREEN context=%d\n", display0_context()); return 3; }
    if (show && !seconds && !ring_moving()) { fprintf(stderr, "CPTILE_RING_IDLE\n"); return 7; }
    g_yuv = malloc((size_t)MAX_W * MAX_H * 3 / 2);
    frame = malloc((size_t)MAX_W * MAX_H * 3 / 2);
    nvss = dlopen("libnvss_video.so", RTLD_NOW | RTLD_GLOBAL);
    nvmedia = dlopen("libnvmedia.so", RTLD_NOW | RTLD_GLOBAL);
    if (!g_yuv || !frame || !nvss || !nvmedia) { fprintf(stderr, "cptile: dlopen failed: %s\n", dlerror()); return 4; }
    nv_open = (NvSSStatus (*)(void **, const NvSSVideoOpenParams *))dlsym(nvss, "NvSSVideoOpen");
    nv_configure = (NvSSStatus (*)(void *, const NvSSVideoStreamParams *))dlsym(nvss, "NvSSVideoStreamConfigure");
    nv_decode = (NvSSStatus (*)(void *, const NvSSVideoAccessUnit *, uint32_t))dlsym(nvss, "NvSSVideoDecode");
    nv_close = (NvSSStatus (*)(void *))dlsym(nvss, "NvSSVideoClose");
    surf_lock = (int32_t (*)(void *, SurfaceMap *))dlsym(nvmedia, "NvMediaVideoSurfaceLock");
    surf_unlock = (void (*)(void *))dlsym(nvmedia, "NvMediaVideoSurfaceUnlock");
    if (!nv_open || !nv_configure || !nv_decode || !nv_close || !surf_lock || !surf_unlock) {
        fprintf(stderr, "cptile: NvSS/NvMedia symbols missing\n"); return 4;
    }

    if (show) {
        if (displayable_known(TILE_DISPLAYABLE) != 0) { fprintf(stderr, "CPTILE_DISPLAYABLE_%d_IN_USE_OR_QUERY_FAILED\n", TILE_DISPLAYABLE); return 5; }
        const char *gl_missing = load_gl();
        if (gl_missing) { fprintf(stderr, "cptile: GL load failed: %s\n", gl_missing); return 5; }
        dlib = dlopen("libdisplayinit.so", RTLD_NOW | RTLD_GLOBAL);
        if (dlib) {
            display_init = (void (*)(int *, int *))dlsym(dlib, "display_init");
            create_window = (int (*)(EGLDisplay, EGLConfig, int, int, int, EGLNativeWindowType *, int *))dlsym(dlib, "display_create_window");
            destroy_window = (void (*)(int))dlsym(dlib, "display_destroy_window");
        }
        if (!display_init || !create_window || !destroy_window) { fprintf(stderr, "cptile: libdisplayinit missing\n"); return 5; }
        display_init(0, 0);
        dpy = eglGetDisplay(EGL_DEFAULT_DISPLAY);
        if (dpy == EGL_NO_DISPLAY || !eglInitialize(dpy, NULL, NULL) || !eglChooseConfig(dpy, cfg_attr, &cfg, 1, &count) || count < 1 ||
            create_window(dpy, cfg, SCREEN_W, SCREEN_H, TILE_DISPLAYABLE, &win, &kdwin) != 1 ||
            (surf = eglCreateWindowSurface(dpy, cfg, win, NULL)) == EGL_NO_SURFACE ||
            (ctx = eglCreateContext(dpy, cfg, EGL_NO_CONTEXT, ctx_attr)) == EGL_NO_CONTEXT ||
            !eglMakeCurrent(dpy, surf, surf, ctx) || !(prog = yuv_program())) {
            fprintf(stderr, "cptile: EGL/window setup failed egl=0x%x\n", eglGetError()); if (kdwin) destroy_window(kdwin); _exit(5);
        }
        glUseProgram(prog);
        glUniform1i(glGetUniformLocation(prog, "ty"), 0);
        glUniform1i(glGetUniformLocation(prog, "tu"), 1);
        glUniform1i(glGetUniformLocation(prog, "tv"), 2);
        glGenTextures(3, tex);
        { int i; for (i = 0; i < 3; ++i) {
            glActiveTexture(GL_TEXTURE0 + i); glBindTexture(GL_TEXTURE_2D, tex[i]);
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR); glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
            glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE); glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
        } }
        glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
        glVertexAttribPointer(0, 2, GL_FLOAT, GL_FALSE, 16, quad); glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, 16, quad + 2);
        glEnableVertexAttribArray(0); glEnableVertexAttribArray(1);
        /* Transparent outside the tile: if the stacking order were the reverse of
         * what probe 1 suggests, the HMI would still show around the tile. */
        glClearColor(0, 0, 0, 0); glClear(GL_COLOR_BUFFER_BIT); eglSwapBuffers(dpy, surf);
        fprintf(stderr, "cptile: window %dx%d displayable=%d ready\n", SCREEN_W, SCREEN_H, TILE_DISPLAYABLE);
    }

    started = now_us();
    da.deadline = seconds ? started + (uint64_t)seconds * 1000000ULL : UINT64_MAX;
    c0 = times(&t0);
    since = started;
    if (pthread_create(&th, NULL, decode_thread, &da) != 0 || pthread_create(&cth, NULL, context_thread, NULL) != 0) _exit(6);
    while (g_run) {
        int c;
        uint64_t at;
        pthread_mutex_lock(&g_ctx_mx); c = g_ctx; at = g_ctx_at; pthread_mutex_unlock(&g_ctx_mx);
        if (at >= since) { /* leave as soon as the HMI does; ignore samples from before our own switch */
            if (c != (active ? TILE_CONTEXT : HOME_CONTEXT)) {
                fprintf(stderr, "cptile: display 0 context=%d, stopping\n", c);
                if (c != TILE_CONTEXT) active = 0; /* the HMI took over: do not touch its context */
                break;
            }
        }
        if (show) {
            uint32_t w = 0, h = 0;
            /* Copy out under the lock, upload outside it: the NvSS render thread waits on g_mx. */
            pthread_mutex_lock(&g_mx);
            if (g_seq != last_seq) {
                w = g_w; h = g_h;
                memcpy(frame, g_yuv, (size_t)w * h + 2 * (size_t)((w + 1) / 2) * ((h + 1) / 2));
                last_seq = g_seq;
            }
            pthread_mutex_unlock(&g_mx);
            if (w) {
                uint32_t cw = (w + 1) / 2, ch = (h + 1) / 2, i;
                const uint8_t *plane[3] = {frame, frame + (size_t)w * h, frame + (size_t)w * h + (size_t)cw * ch};
                for (i = 0; i < 3; ++i) {
                    uint32_t pw = i ? cw : w, ph = i ? ch : h;
                    glActiveTexture(GL_TEXTURE0 + i); glBindTexture(GL_TEXTURE_2D, tex[i]);
                    if (w != tw || h != th_) glTexImage2D(GL_TEXTURE_2D, 0, GL_LUMINANCE, pw, ph, 0, GL_LUMINANCE, GL_UNSIGNED_BYTE, plane[i]);
                    else glTexSubImage2D(GL_TEXTURE_2D, 0, 0, 0, pw, ph, GL_LUMINANCE, GL_UNSIGNED_BYTE, plane[i]);
                }
                tw = w; th_ = h;
                /* Fill the tile height, center-crop the width (800x480 -> 908x545). */
                int vw = (int)((uint64_t)w * TILE_H / h), vx = TILE_X + (TILE_W - vw) / 2;
                int gl_y = SCREEN_H - (TILE_Y + TILE_H);
                glDisable(GL_SCISSOR_TEST); glClear(GL_COLOR_BUFFER_BIT);
                glEnable(GL_SCISSOR_TEST); glScissor(TILE_X, gl_y, TILE_W, TILE_H);
                glViewport(vx, gl_y, vw, TILE_H);
                glDrawArrays(GL_TRIANGLE_FAN, 0, 4);
                if (!eglSwapBuffers(dpy, surf)) { fprintf(stderr, "cptile: swap failed 0x%x\n", eglGetError()); break; }
                ++drawn;
                if (!active) { /* first frame is on screen before the context changes */
                    char id[8], cx[8];
                    char *dc[] = {"dmdt", "dc", cx, "16", id, NULL};
                    snprintf(cx, sizeof(cx), "%d", TILE_CONTEXT); snprintf(id, sizeof(id), "%d", TILE_DISPLAYABLE);
                    if (dmdt(dc, NULL, 0) != 0 || switch_display0(TILE_CONTEXT) != 0) {
                        fprintf(stderr, "cptile: context %d declare/switch failed\n", TILE_CONTEXT);
                        active = 1; break; /* cleanup restores only if 96 is actually active */
                    }
                    active = 1; since = now_us();
                    fprintf(stderr, "cptile: display 0 -> context %d (HMI over tile)\n", TILE_CONTEXT);
                }
            }
        }
        if (now_us() - report >= (seconds ? 1000000ULL : 60000000ULL)) {
            report = now_us();
            fprintf(stderr, "cptile: t=%llus submitted=%llu decode_err=%llu last=0x%08x configs=%llu overruns=%llu mixer=%llu lock_fail=%llu frames=%llu %ux%u drawn=%llu\n",
                    (unsigned long long)((report - started) / 1000000ULL), (unsigned long long)g_submitted, (unsigned long long)g_decode_err,
                    (unsigned)g_last_status, (unsigned long long)g_configs, (unsigned long long)g_overruns,
                    (unsigned long long)g_mixer_calls, (unsigned long long)g_lock_fail, (unsigned long long)g_seq, g_w, g_h,
                    (unsigned long long)drawn);
        }
        usleep(show ? 5000 : 50000);
    }
    g_run = 0;
    pthread_join(th, NULL);
    pthread_join(cth, NULL);
    c1 = times(&t1);
    if (active && display0_context() == TILE_CONTEXT) fprintf(stderr, "cptile: restore context %d rc=%d\n", HOME_CONTEXT, switch_display0(HOME_CONTEXT));
    {
        long hz = sysconf(_SC_CLK_TCK);
        double wall = (double)(c1 - c0) / hz, cpu = (double)(t1.tms_utime + t1.tms_stime - t0.tms_utime - t0.tms_stime) / hz;
        fprintf(stderr, "CPTILE_RESULT mode=%s variant=%s wall_s=%.1f cpu_s=%.2f cpu_pct=%.1f submitted=%llu decode_err=%llu mixer=%llu frames=%llu size=%ux%u drawn=%llu\n",
                mode, variant, wall, cpu, wall > 0 ? 100.0 * cpu / wall : 0.0, (unsigned long long)g_submitted,
                (unsigned long long)g_decode_err, (unsigned long long)g_mixer_calls, (unsigned long long)g_seq, g_w, g_h,
                (unsigned long long)drawn);
        result = g_seq > 0 ? 0 : 1;
    }
    /* Like cpvc-mirror: skip display_deinit (it can block a standalone client); exit releases the rest. */
    if (dpy != EGL_NO_DISPLAY) {
        /* cpvc-mirror order: the native window goes only after its EGL surface (run 1 crashed in kdThreadJoin). */
        eglMakeCurrent(dpy, EGL_NO_SURFACE, EGL_NO_SURFACE, EGL_NO_CONTEXT);
        if (ctx != EGL_NO_CONTEXT) eglDestroyContext(dpy, ctx);
        if (surf != EGL_NO_SURFACE) eglDestroySurface(dpy, surf);
        if (kdwin) destroy_window(kdwin); /* unregisters displayable 77, so step 2 can run again */
        eglTerminate(dpy);
    }
    _exit(result);
}
