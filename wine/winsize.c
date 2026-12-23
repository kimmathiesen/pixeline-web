/* Tells the launcher that a game wants a larger screen than 800x600: writes the size of the first
 * window that is about 1024x768 to C:\winsize.txt. X only knows the part of it that fits. */
#include <windows.h>
#include <stdio.h>

static int width, height;

static BOOL CALLBACK look(HWND window, LPARAM unused)
{
    RECT r;
    if (IsWindowVisible(window) && window != GetDesktopWindow() && GetWindowRect(window, &r)
        && r.right - r.left >= 1000 && r.bottom - r.top >= 700) {
        width = r.right - r.left;
        height = r.bottom - r.top;
    }
    return TRUE;
}

int main(void)
{
    for (int i = 0; i < 240 && !width; i++) {
        Sleep(500);
        EnumWindows(look, 0);
    }
    if (width) {
        FILE *f = fopen("C:\\winsize.txt", "w");
        if (f) {
            fprintf(f, "%dx%d", width, height);
            fclose(f);
        }
    }
    return 0;
}
