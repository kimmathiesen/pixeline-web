/* Starts a game and tells the launcher if it wants a larger screen than 800x600: writes the size of
 * the first window that is about 1024x768 to C:\winsize.txt. X only knows the part of it that fits.
 * It starts the game itself, as a second start on Wine's desktop while the game changes its window
 * can leave the game black. */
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

/* The command line without this program's own name */
static WCHAR *rest(WCHAR *line)
{
    BOOL quoted = FALSE;
    for (; *line && (quoted || (*line != ' ' && *line != '\t')); line++)
        if (*line == '"')
            quoted = !quoted;
    while (*line == ' ' || *line == '\t')
        line++;
    return line;
}

int main(void)
{
    STARTUPINFOW start = { .cb = sizeof(start) };
    PROCESS_INFORMATION game;
    if (!CreateProcessW(NULL, rest(GetCommandLineW()), NULL, NULL, FALSE, 0, NULL, NULL, &start, &game))
        return 1;
    CloseHandle(game.hThread);
    CloseHandle(game.hProcess);
    Sleep(5000);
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
