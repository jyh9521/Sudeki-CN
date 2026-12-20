// Checks zhcn.dll against the real text routine without running the game.
//   plugin_test.exe <SUDEKI.exe> <zhcn.dll>
// The plugin patches the main module, so the two instructions of SUDEKI.exe
// are first copied over the same offsets of this process's own image.
#include <windows.h>

#include <cstdarg>
#include <cstdio>
#include <cstring>
#include <cwchar>

#include "sudekifix_api.h"

unsigned char g_room[0x300000];

static void __cdecl Log(const char* fmt, ...) {
    va_list a;
    va_start(a, fmt);
    vprintf(fmt, a);
    va_end(a);
    puts("");
}

int main(int argc, char** argv) {
    if (argc < 3) return 2;
    HMODULE game = LoadLibraryExA(argv[1], nullptr, DONT_RESOLVE_DLL_REFERENCES);
    HMODULE dll = LoadLibraryA(argv[2]);
    if (!game || !dll) return printf("cannot load inputs (%lu)\n", GetLastError()), 1;
    auto init = reinterpret_cast<SudekiFixModInitFn>(GetProcAddress(dll, "SudekiFixModInit"));
    auto* self = reinterpret_cast<unsigned char*>(GetModuleHandleW(nullptr));
    const unsigned int rva = 0x1f7530, size = 0x428;
    if (self + rva < g_room || self + rva + size > g_room + sizeof(g_room)) return puts("test image layout changed"), 1;
    SudekiFixApi api{};
    api.api_version = SUDEKIFIX_API_VERSION;
    api.struct_size = sizeof(api);
    api.log = &Log;
    if (!init || init(&api)) return puts("FAIL: patched unknown code"), 1;
    memcpy(self + rva, reinterpret_cast<unsigned char*>(game) + rva, size);
    // the quit question: same instruction, pointer as the loader would relocate it
    auto* push = self + 0xa23be;
    const unsigned char* game_push = reinterpret_cast<unsigned char*>(game) + 0xa23be;
    const unsigned char* text = self + 0x2cb19c;
    push[0] = game_push[0];
    memcpy(push + 1, &text, 4);
    const wchar_t* shown = nullptr;
    memcpy(&shown, game_push + 1, 4);
    if (wcscmp(shown, L"Are you sure you want to quit?") != 0) return puts("FAIL: wrong address of the quit question"), 1;
    if (!init(&api)) return puts("FAIL: declined the real code"), 1;
    memcpy(&shown, push + 1, 4);
    if (push[0] != 0x68 || shown[0] != 0x786e) return puts("FAIL: quit question not replaced"), 1;

    const unsigned char* orig = reinterpret_cast<unsigned char*>(game) + rva;
    int changed = 0;
    for (unsigned int i = 0; i < size; ++i) changed += self[rva + i] != orig[i];
    const unsigned char want1[] = {0x03, 0xc9, 0x90}, want2[] = {0x03, 0xff, 0x90};
    if (changed != 6 || memcmp(self + 0x1f75f5, want1, 3) || memcmp(self + 0x1f7611, want2, 3))
        return printf("FAIL: %d bytes changed\n", changed), 1;
    puts("PASS: 6 bytes changed in the text routine");
    return 0;
}
