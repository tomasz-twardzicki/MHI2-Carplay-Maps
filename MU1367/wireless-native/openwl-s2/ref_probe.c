/* SPDX-License-Identifier: GPL-3.0-or-later */
/* v1.7.1-e ref-probe test (tester report 2026-12-21: on quick zoom/turns the dash shows one frame of an older map with
 * the new labels torn across it). Inserted into the bridge by build-bridge.py (refprobe_source), -DALTSCREEN_REF_PROBE.
 * Reads the SPS/PPS and every slice header up to dec_ref_pic_marking (ITU-T H.264 7.3.3) and counts what a frame may
 * refer to. Acts only on a P frame that reorders its reference list away from the previous picture or touches long-term
 * references: that frame and every one after it are dropped until the next IDR, and an IDR is requested at once (the
 * request file: the core on cable, airplayd on wireless). The AID keeps showing the last good picture meanwhile.
 * A frame that only allows more than one reference (num_ref_idx_active > 1) is counted, never dropped: which reference
 * each block uses is inside the slice data, and a rule on that count alone could drop every frame. */

static uint32_t read_nal_size(const uint8_t *data, unsigned int length_size);

#define RP_HDR_MAX 256U      /* unescaped bytes of a slice header kept; a longer header counts as bad, never acted on */
#define RP_EVENT_LOGS 40U    /* per-event lines per kind; counters go on in the metrics line */

typedef struct {
    const uint8_t *p;
    size_t n, pos;           /* in bits */
    int bad;
} RpBits;

typedef struct {
    int ok;
    unsigned profile, level, chroma, sep_plane, log2_fn, poc_type, log2_poc, poc_zero, max_refs, gaps, frame_only;
    unsigned entropy, bottom_poc, slice_groups, ref_l0, ref_l1, wpred, wbipred, redundant;
    uint8_t sps[64], pps[64];
    size_t sps_n, pps_n;
} RpParams;

static RpParams g_rp;
static unsigned long g_rp_multi, g_rp_reorder, g_rp_longterm, g_rp_mmco, g_rp_fn_gap, g_rp_bad, g_rp_b, g_rp_drop,
    g_rp_acts, g_rp_frames;
static unsigned g_rp_max_active, g_rp_last_fn;
static int g_rp_have_fn, g_rp_skip;
static unsigned g_rp_logged[4];

static unsigned rp_bit(RpBits *b)
{
    unsigned v;
    if (b->pos >= b->n) { b->bad = 1; return 0; }
    v = (b->p[b->pos >> 3] >> (7U - (b->pos & 7U))) & 1U;
    ++b->pos;
    return v;
}

static unsigned rp_u(RpBits *b, unsigned k)
{
    unsigned v = 0;
    while (k--) v = (v << 1) | rp_bit(b);
    return v;
}

static unsigned rp_ue(RpBits *b)
{
    unsigned z = 0;
    while (!rp_bit(b) && !b->bad) if (++z > 31U) { b->bad = 1; return 0; }
    return z ? ((1U << z) - 1U + rp_u(b, z)) : 0U;
}

static int rp_se(RpBits *b)
{
    unsigned k = rp_ue(b);
    return (k & 1U) ? (int)((k + 1U) / 2U) : -(int)(k / 2U);
}

/* NAL payload (header byte skipped) without emulation prevention bytes, at most cap bytes */
static size_t rp_unescape(const uint8_t *nal, size_t n, uint8_t *out, size_t cap)
{
    size_t i, o = 0, zeros = 0;
    for (i = 1; i < n && o < cap; ++i) {
        if (zeros >= 2U && nal[i] == 3U) { zeros = 0; continue; }
        zeros = nal[i] ? 0 : zeros + 1U;
        out[o++] = nal[i];
    }
    return o;
}

static void rp_hex(char *dst, const uint8_t *b, size_t n)
{
    static const char X[] = "0123456789abcdef";
    size_t i;
    for (i = 0; i < n; ++i) { dst[2 * i] = X[b[i] >> 4]; dst[2 * i + 1] = X[b[i] & 15U]; }
    dst[2 * n] = 0;
}

static void rp_scaling(RpBits *b, unsigned size)
{
    unsigned j, last = 8, next = 8;
    for (j = 0; j < size && !b->bad; ++j) {
        if (next) next = (last + (unsigned)(rp_se(b) + 256)) % 256U;
        last = next ? next : last;
    }
}

/* called with every new avcC; logs the parameters only when the SPS or PPS changed */
static void ref_probe_config(const AvcConfig *c)
{
    RpParams r;
    uint8_t u[64];
    RpBits b;
    unsigned i;
    char hs[129], hp[129];
    if (c->sps_size > sizeof r.sps || c->pps_size > sizeof r.pps) {
        if (g_rp.ok || !g_rp_bad) cpmap_log_fprintf(stderr, CPMAP_BRIDGE_LOG_LIMIT, "bridge: ref-probe sps=%u pps=%u too long: probe off\n",
                                                    (unsigned)c->sps_size, (unsigned)c->pps_size);
        g_rp.ok = 0; ++g_rp_bad;
        return;
    }
    if (g_rp.sps_n == c->sps_size && g_rp.pps_n == c->pps_size && !memcmp(g_rp.sps, c->sps, c->sps_size) &&
        !memcmp(g_rp.pps, c->pps, c->pps_size)) return;
    memset(&r, 0, sizeof r);
    memcpy(r.sps, c->sps, c->sps_size); r.sps_n = c->sps_size;
    memcpy(r.pps, c->pps, c->pps_size); r.pps_n = c->pps_size;
    memset(&b, 0, sizeof b); b.p = u; b.n = rp_unescape(c->sps, c->sps_size, u, sizeof u) * 8U;
    r.profile = rp_u(&b, 8); rp_u(&b, 8); r.level = rp_u(&b, 8); rp_ue(&b);
    r.chroma = 1;
    if (r.profile == 100 || r.profile == 110 || r.profile == 122 || r.profile == 244 || r.profile == 44 || r.profile == 83 ||
        r.profile == 86 || r.profile == 118 || r.profile == 128 || r.profile == 138 || r.profile == 139 || r.profile == 134 ||
        r.profile == 135) {
        r.chroma = rp_ue(&b);
        if (r.chroma == 3U) r.sep_plane = rp_bit(&b);
        rp_ue(&b); rp_ue(&b); rp_bit(&b);
        if (rp_bit(&b))
            for (i = 0; i < (r.chroma != 3U ? 8U : 12U); ++i)
                if (rp_bit(&b)) rp_scaling(&b, i < 6U ? 16U : 64U);
    }
    r.log2_fn = rp_ue(&b) + 4U;
    r.poc_type = rp_ue(&b);
    if (r.poc_type == 0U) r.log2_poc = rp_ue(&b) + 4U;
    else if (r.poc_type == 1U) {
        unsigned cyc;
        r.poc_zero = rp_bit(&b); rp_se(&b); rp_se(&b);
        cyc = rp_ue(&b);
        for (i = 0; i < cyc && !b.bad; ++i) rp_se(&b);
    }
    r.max_refs = rp_ue(&b);
    r.gaps = rp_bit(&b);
    rp_ue(&b); rp_ue(&b);
    r.frame_only = rp_bit(&b);
    r.ok = !b.bad && r.log2_fn <= 16U && r.log2_poc <= 16U && r.poc_type <= 2U && r.chroma <= 3U;
    memset(&b, 0, sizeof b); b.p = u; b.n = rp_unescape(c->pps, c->pps_size, u, sizeof u) * 8U;
    rp_ue(&b); rp_ue(&b);
    r.entropy = rp_bit(&b);
    r.bottom_poc = rp_bit(&b);
    r.slice_groups = rp_ue(&b) + 1U;
    if (r.slice_groups == 1U) {
        r.ref_l0 = rp_ue(&b) + 1U; r.ref_l1 = rp_ue(&b) + 1U;
        r.wpred = rp_bit(&b); r.wbipred = rp_u(&b, 2);
        rp_se(&b); rp_se(&b); rp_se(&b); rp_bit(&b); rp_bit(&b);
        r.redundant = rp_bit(&b);
    }
    r.ok = r.ok && !b.bad && r.slice_groups == 1U && r.ref_l0 <= 32U && r.ref_l1 <= 32U;
    memcpy(&g_rp, &r, sizeof g_rp);   /* a struct copy becomes __aeabi_memcpy8, which the QNX 6.5 libc lacks */
    g_rp_have_fn = 0;
    rp_hex(hs, c->sps, c->sps_size); rp_hex(hp, c->pps, c->pps_size);
    cpmap_log_fprintf(stderr, CPMAP_BRIDGE_LOG_LIMIT,
            "bridge: ref-probe sps=%s pps=%s profile=%u level=%u max_num_ref_frames=%u gaps_allowed=%u poc_type=%u "
            "log2_max_frame_num=%u frame_mbs_only=%u cabac=%u num_ref_idx_default=%u/%u weighted=%u/%u slice_groups=%u "
            "redundant=%u probe=%s\n",
            hs, hp, r.profile, r.level, r.max_refs, r.gaps, r.poc_type, r.log2_fn, r.frame_only, r.entropy, r.ref_l0,
            r.ref_l1, r.wpred, r.wbipred, r.slice_groups, r.redundant, r.ok ? "on" : "off");
}

static void rp_event(unsigned kind, const char *what, uint32_t sequence, unsigned fn, unsigned active, unsigned detail)
{
    if (g_rp_logged[kind] >= RP_EVENT_LOGS) return;
    ++g_rp_logged[kind];
    cpmap_log_fprintf(stderr, CPMAP_BRIDGE_LOG_LIMIT,
            "bridge: ref-probe %s sequence=%u t_ms=%llu frame_num=%u active=%u detail=%u frames=%lu\n",
            what, sequence, (unsigned long long)(monotonic_us() / 1000ULL), fn, active, detail, g_rp_frames);
}

static int rp_ref_list(RpBits *b, int *far, unsigned *first)
{
    unsigned idc, n = 0;
    if (!rp_bit(b)) return 0;
    while (!b->bad && (idc = rp_ue(b)) != 3U) {
        unsigned v;
        if (idc > 5U || ++n > 33U) { b->bad = 1; break; }
        v = rp_ue(b);
        if (n == 1U) *first = idc * 1000U + v;
        /* idc 0 with abs_diff_pic_num_minus1 0 is the previous picture: that alone is no reach further back */
        if (idc != 0U || v != 0U) *far = 1;
    }
    return 1;
}

/* one slice NAL; returns 1 = act (reorder/long-term), 0 = fine, -1 = not parsed */
static int rp_slice(const uint8_t *nal, size_t n, uint32_t sequence, int *first_slice)
{
    uint8_t u[RP_HDR_MAX];
    RpBits b;
    unsigned type, ref_idc = (nal[0] >> 5) & 3U, idr = (nal[0] & 0x1fU) == 5U, fn, field = 0, active = 0, i;
    unsigned first = 0, detail = 0;
    int far = 0, act = 0, reorder = 0;
    memset(&b, 0, sizeof b); b.p = u; b.n = rp_unescape(nal, n, u, sizeof u) * 8U;
    rp_ue(&b);
    type = rp_ue(&b) % 5U;
    rp_ue(&b);
    if (g_rp.sep_plane) rp_u(&b, 2);
    fn = rp_u(&b, g_rp.log2_fn);
    if (!g_rp.frame_only && (field = rp_bit(&b))) rp_bit(&b);
    if (idr) rp_ue(&b);
    if (g_rp.poc_type == 0U) { rp_u(&b, g_rp.log2_poc); if (g_rp.bottom_poc && !field) rp_se(&b); }
    if (g_rp.poc_type == 1U && !g_rp.poc_zero) { rp_se(&b); if (g_rp.bottom_poc && !field) rp_se(&b); }
    if (g_rp.redundant) rp_ue(&b);
    if (type == 1U) { rp_bit(&b); ++g_rp_b; }
    if (type == 0U || type == 1U || type == 3U) {
        unsigned a0 = g_rp.ref_l0, a1 = g_rp.ref_l1;
        if (rp_bit(&b)) { a0 = rp_ue(&b) + 1U; if (type == 1U) a1 = rp_ue(&b) + 1U; }
        active = a0;
        if (a0 > 32U || a1 > 32U) b.bad = 1;
        if (!b.bad) {
            reorder = rp_ref_list(&b, &far, &first);
            if (type == 1U) rp_ref_list(&b, &far, &first);
        }
        if (!b.bad && ((g_rp.wpred && type != 1U) || (g_rp.wbipred == 1U && type == 1U))) {
            unsigned lists = type == 1U ? 2U : 1U, l;
            rp_ue(&b);
            if (g_rp.chroma && !g_rp.sep_plane) rp_ue(&b);
            for (l = 0; l < lists && !b.bad; ++l)
                for (i = 0; i < (l ? a1 : a0) && !b.bad; ++i) {
                    if (rp_bit(&b)) { rp_se(&b); rp_se(&b); }
                    if (g_rp.chroma && !g_rp.sep_plane && rp_bit(&b)) { rp_se(&b); rp_se(&b); rp_se(&b); rp_se(&b); }
                }
        }
    }
    if (ref_idc && !b.bad) {
        if (idr) {
            rp_bit(&b);
            if (rp_bit(&b)) { ++g_rp_longterm; rp_event(1, "idr-long-term", sequence, fn, active, 0); }   /* an IDR resets the DPB: logged only */
        } else if (rp_bit(&b)) {
            unsigned op, k = 0;
            while (!b.bad && (op = rp_ue(&b)) != 0U) {
                if (op > 6U || ++k > 66U) { b.bad = 1; break; }
                if (op == 1U || op == 3U) rp_ue(&b);
                if (op == 2U) rp_ue(&b);
                if (op == 3U || op == 6U) rp_ue(&b);
                if (op == 4U) rp_ue(&b);
                if (op >= 2U && op != 5U) { ++g_rp_longterm; act = 1; detail = op; }
                else ++g_rp_mmco;
            }
        }
    }
    if (b.bad) {
        ++g_rp_bad;
        rp_event(3, "slice-not-parsed", sequence, fn, active, (unsigned)(nal[0] & 0x1fU));
        return -1;
    }
    if (*first_slice) {
        *first_slice = 0;
        if (active > 1U) ++g_rp_multi;
        if (active > g_rp_max_active) g_rp_max_active = active;
        /* a reference frame must carry the next frame_num unless gaps are allowed (7.4.3) */
        if (idr) { g_rp_have_fn = 1; g_rp_last_fn = fn; }
        else if (ref_idc) {
            if (g_rp_have_fn && fn != ((g_rp_last_fn + 1U) & ((1U << g_rp.log2_fn) - 1U)) && fn != g_rp_last_fn) {
                ++g_rp_fn_gap;
                rp_event(2, "frame-num-gap", sequence, fn, active, g_rp_last_fn);
            }
            g_rp_have_fn = 1; g_rp_last_fn = fn;
        }
    }
    if (reorder && far) { ++g_rp_reorder; act = 1; detail = first; }
    if (act) rp_event(0, reorder && far ? "reorder" : "long-term", sequence, fn, active, detail);
    return act;
}

/* every frame, before it is queued; returns 1 when it must be dropped */
static int ref_probe_frame(const AvcConfig *c, const uint8_t *data, size_t size, int keyframe, uint32_t sequence)
{
    size_t off = 0;
    int act = 0, first_slice = 1;
    ++g_rp_frames;
    if (keyframe && g_rp_skip) {
        g_rp_skip = 0;
        cpmap_log_fprintf(stderr, CPMAP_BRIDGE_LOG_LIMIT, "bridge: ref-probe resume-idr sequence=%u dropped=%lu\n",
                          sequence, g_rp_drop);
    }
    if (g_rp.ok) {
        while (off + c->length_size <= size) {
            uint32_t n = read_nal_size(data + off, c->length_size);
            unsigned t;
            off += c->length_size;
            if (n == 0 || n > size - off) break;
            t = data[off] & 0x1fU;
            if ((t == 1U || t == 5U) && rp_slice(data + off, n, sequence, &first_slice) > 0) act = 1;
            off += n;
        }
    }
    if (keyframe) return 0;
    if (act && !g_rp_skip) {
        int status = request_fresh_idr();
        g_rp_skip = 1;
        ++g_rp_acts;
        if (g_rp_acts <= RP_EVENT_LOGS)
            cpmap_log_fprintf(stderr, CPMAP_BRIDGE_LOG_LIMIT,
                    "bridge: ref-probe drop-until-idr sequence=%u idr_request=%d acts=%lu\n", sequence, status, g_rp_acts);
    }
    if (g_rp_skip) { ++g_rp_drop; return 1; }
    return 0;
}
