/* Functions of libudev that libudev-zero has not. There is no udevd here, so
 * nothing is ever waiting in its queue. */
#include <stdlib.h>
#include <string.h>
#include <errno.h>
#include <sys/eventfd.h>
#include <unistd.h>

struct udev;
struct udev_device;
struct udev_list_entry;
struct udev *udev_ref(struct udev *);
struct udev *udev_unref(struct udev *);
int udev_device_has_tag(struct udev_device *, const char *);

void *udev_get_userdata(struct udev *u) { (void)u; return NULL; }
void udev_set_userdata(struct udev *u, void *p) { (void)u; (void)p; }
int udev_device_has_current_tag(struct udev_device *d, const char *t) { return udev_device_has_tag(d, t); }

struct udev_queue { int refs, fd; struct udev *udev; };
struct udev_queue *udev_queue_new(struct udev *u) { struct udev_queue *q = calloc(1, sizeof *q); if (q) { q->refs = 1; q->fd = -1; q->udev = u ? udev_ref(u) : NULL; } return q; }
struct udev_queue *udev_queue_ref(struct udev_queue *q) { if (q) __atomic_add_fetch(&q->refs, 1, __ATOMIC_RELAXED); return q; }
struct udev_queue *udev_queue_unref(struct udev_queue *q) {
    if (q && !__atomic_sub_fetch(&q->refs, 1, __ATOMIC_ACQ_REL)) { if (q->fd >= 0) close(q->fd); if (q->udev) udev_unref(q->udev); free(q); }
    return NULL;
}
struct udev *udev_queue_get_udev(struct udev_queue *q) { return q->udev; }
unsigned long long udev_queue_get_kernel_seqnum(struct udev_queue *q) { (void)q; return 0; }
unsigned long long udev_queue_get_udev_seqnum(struct udev_queue *q) { (void)q; return 0; }
int udev_queue_get_udev_is_active(struct udev_queue *q) { (void)q; return 1; }
int udev_queue_get_queue_is_empty(struct udev_queue *q) { (void)q; return 1; }
int udev_queue_get_seqnum_is_finished(struct udev_queue *q, unsigned long long n) { (void)q; (void)n; return 1; }
int udev_queue_get_seqnum_sequence_is_finished(struct udev_queue *q, unsigned long long a, unsigned long long b) { (void)q; (void)a; (void)b; return 1; }
struct udev_list_entry *udev_queue_get_queued_list_entry(struct udev_queue *q) { (void)q; errno = ENODATA; return NULL; }
int udev_queue_get_fd(struct udev_queue *q) { if (q->fd < 0) q->fd = eventfd(0, EFD_CLOEXEC | EFD_NONBLOCK); return q->fd < 0 ? -errno : q->fd; }
int udev_queue_flush(struct udev_queue *q) { (void)q; return 0; }

/* what may not be in the name of a link becomes \xNN */
int udev_util_encode_string(const char *s, char *out, size_t len) {
    static const char ok[] = "#+-.:=@_/";
    size_t j = 0;
    if (!s || !out) return -EINVAL;
    for (; *s; s++) {
        unsigned char c = *s;
        if ((c >= '0' && c <= '9') || (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || c >= 0x80 || strchr(ok, c)) { if (len - j < 2) return -EINVAL; out[j++] = c; }
        else { if (len - j < 5) return -EINVAL; out[j++] = '\\'; out[j++] = 'x'; out[j++] = "0123456789abcdef"[c >> 4]; out[j++] = "0123456789abcdef"[c & 15]; }
    }
    if (len <= j) return -EINVAL;
    out[j] = 0;
    return 0;
}
