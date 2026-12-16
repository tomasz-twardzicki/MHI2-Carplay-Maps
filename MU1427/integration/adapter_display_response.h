/* SPDX-License-Identifier: GPL-3.0-or-later
 * MU1427 adapter compatibility: separate display-property response. Included after the core's
 * existing display builder; never maintains a second geometry definition.
 * Factory prototype is pinned by test-adapter.py against MU1427 libairplay.
 */
typedef void *(*DisplayPropertyCopyFn)(void *, uint32_t, const void *,
                                      const void *, OSStatus *);
typedef unsigned long (*DisplayPropertyTypeFn)(const void *);
typedef unsigned long (*DisplayPropertyTypeIDFn)(void);
typedef unsigned char (*DisplayPropertyEqualFn)(const void *, const void *);

/* Missing, malformed, symlinked or unreadable preferences disable the option.
 * Templates are immutable and include their CRC. This comparison checks the
 * entire canonical ON record, including the CRC and trailing newline.
 */
static int adapter_cluster_preference(void)
{
    static const char on_record[] = "format=1\nenabled=1\ngeneration=1\ncrc32=1178897c\n";
    const char *root = getenv("CPVC_DISPLAY_STATE_DIR");
    char path[512], data[sizeof(on_record)];
    struct stat st;
    int fd, n;
    ssize_t size;
    if (!root || !root[0]) root = "/mnt/icab/persistent/cpmap-ui";
    n = snprintf(path, sizeof(path), "%s/adapter-cluster.state", root);
    if (n < 0 || (size_t)n >= sizeof(path) || lstat(path, &st) ||
        !S_ISREG(st.st_mode)) return 0;
    fd = open(path, O_RDONLY | O_NONBLOCK);
    if (fd < 0) return 0;
    if (fstat(fd, &st) || !S_ISREG(st.st_mode)) { close(fd); return 0; }
    do { size = read(fd, data, sizeof(data)); } while (size < 0 && errno == EINTR);
    close(fd);
    return size == (ssize_t)(sizeof(on_record) - 1) &&
        memcmp(data, on_record, sizeof(on_record) - 1) == 0;
}

static int display_property_opted_in(void)
{
    return enabled() && adapter_cluster_preference();
}

/* The result from the real CopyProperty is owned by its caller. Return it
 * unchanged on any unsupported shape or allocation failure. On success copy
 * the array, retain its original entries, then release the original result.
 */
void *AirPlayReceiverServerPlatformCopyProperty(void *server, uint32_t flags,
                                               const void *property,
                                               const void *qualifier,
                                               OSStatus *error)
{
    DisplayPropertyCopyFn real_function = (DisplayPropertyCopyFn)resolve(
        "AirPlayReceiverServerPlatformCopyProperty");
    DisplayPropertyEqualFn equal;
    DisplayPropertyTypeFn type_of;
    DisplayPropertyTypeIDFn array_type, dictionary_type;
    CFArrayCreateMutableCopyFn copy_array;
    CFArrayGetCountFn get_count;
    CFArrayGetValueAtIndexFn get_value;
    CFArrayAppendValueFn append;
    CFDictionaryGetInt64Fn get_number;
    void *result, *key, *replacement = NULL, *display = NULL;
    OSStatus status = 0;
    long i, count;
    if (!real_function) {
        if (error) *error = -1;
        return NULL;
    }
    result = real_function(server, flags, property, qualifier, error);
    if (error) status = *error;
    if (!display_property_opted_in() || !property || !result || status)
        return result;
    equal = (DisplayPropertyEqualFn)resolve("CFEqual");
    key = make_string("displays");
    i = equal && key ? equal(property, key) : 0;
    release_cf(key);
    if (!i) return result;
    log_object("display-property-original", result);
    type_of = (DisplayPropertyTypeFn)resolve("CFGetTypeID");
    array_type = (DisplayPropertyTypeIDFn)resolve("CFArrayGetTypeID");
    dictionary_type = (DisplayPropertyTypeIDFn)resolve("CFDictionaryGetTypeID");
    copy_array = (CFArrayCreateMutableCopyFn)resolve("CFArrayCreateMutableCopy");
    get_count = (CFArrayGetCountFn)resolve("CFArrayGetCount");
    get_value = (CFArrayGetValueAtIndexFn)resolve("CFArrayGetValueAtIndex");
    append = (CFArrayAppendValueFn)resolve("CFArrayAppendValue");
    get_number = (CFDictionaryGetInt64Fn)resolve("CFDictionaryGetInt64");
    if (!type_of || !array_type || !dictionary_type || !copy_array ||
        !get_count || !get_value || !append || !get_number || type_of(result) != array_type()) {
        log_status("display-property-unsupported", result, -1);
        return result;
    }
    count = get_count(result);
    if (count < 1) {
        log_status("display-property-empty", result, 0);
        return result;
    }
    key = make_string("type");
    if (!key) {
        log_status("display-property-allocation-failed", result, -1);
        return result;
    }
    for (i = 0; i < count; ++i) {
        const void *entry = get_value(result, i);
        if (!entry || type_of(entry) != dictionary_type()) {
            log_status("display-property-malformed", result, -1);
            release_cf(key);
            return result;
        }
        if (get_number(entry, key, &status) == 111 && !status) {
            log_status("display-property-already-present", result, 0);
            release_cf(key);
            return result;
        }
    }
    release_cf(key);
    display = create_alt_display();
    if (display) replacement = copy_array(NULL, 0, result);
    if (replacement) {
        append(replacement, display);
        release_cf(result);
        result = replacement;
        log_object("display-property-injected", result);
    } else {
        log_status("display-property-allocation-failed", result, -1);
    }
    release_cf(display);
    return result;
}

__attribute__((constructor))
static void display_property_probe_loaded(void)
{
    log_status(display_property_opted_in() ? "display-property-probe-enabled" :
               "display-property-probe-disabled", NULL, 0);
}
