/* Caps a game at 60 pictures a second (LD_PRELOAD). Mesa's software OpenGL shows each finished
 * picture with one of these X calls. Uncapped, Byg fly med Mulle Meck runs at 500 a second: it
 * then misses short taps and keeps two processor cores busy. */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <time.h>

#define FRAME 16666667L
#define BIG (320 * 240) /* smaller pictures are parts of the desktop, not frames */

static void pace(unsigned width, unsigned height)
{
    static __thread struct timespec next;
    struct timespec now;
    if (width * height < BIG)
        return;
    clock_gettime(CLOCK_MONOTONIC, &now);
    if (now.tv_sec < next.tv_sec || (now.tv_sec == next.tv_sec && now.tv_nsec < next.tv_nsec))
        clock_nanosleep(CLOCK_MONOTONIC, TIMER_ABSTIME, &next, 0);
    else
        next = now;
    next.tv_nsec += FRAME;
    if (next.tv_nsec >= 1000000000L) {
        next.tv_nsec -= 1000000000L;
        next.tv_sec++;
    }
}

int XShmPutImage(void *d, unsigned long w, void *gc, void *image, int sx, int sy, int x, int y,
                 unsigned width, unsigned height, int event)
{
    static int (*real)(void *, unsigned long, void *, void *, int, int, int, int, unsigned, unsigned, int);
    if (!real)
        real = dlsym(RTLD_NEXT, "XShmPutImage");
    pace(width, height);
    return real(d, w, gc, image, sx, sy, x, y, width, height, event);
}

int XPutImage(void *d, unsigned long w, void *gc, void *image, int sx, int sy, int x, int y,
              unsigned width, unsigned height)
{
    static int (*real)(void *, unsigned long, void *, void *, int, int, int, int, unsigned, unsigned);
    if (!real)
        real = dlsym(RTLD_NEXT, "XPutImage");
    pace(width, height);
    return real(d, w, gc, image, sx, sy, x, y, width, height);
}
