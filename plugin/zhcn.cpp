// Doubles the texture rectangle of every font glyph.
//
// The text routine at VA 0x5f7530 (image base 0x400000) samples 2*w x 2*h
// texels for a glyph that is w x h units on screen. The fonts of this mod
// hold 4*w x 4*h texels, so the two zero-extensions after the first doubling
// are replaced by a second doubling:
//
//   5f75f5  movzx ecx, cx  ->  add ecx, ecx ; nop
//   5f7611  movzx edi, di  ->  add edi, edi ; nop
//
// The upper halves of both registers are already zero at that point. Only the
// running process is changed, not SUDEKI.exe.
#include <windows.h>

#include <cstring>

#include "sudekifix_api.h"

namespace {

struct Patch {
    unsigned int rva;
    unsigned char from[3];
    unsigned char to[3];
};

const Patch kPatches[] = {
    {0x1f75f5, {0x0f, 0xb7, 0xc9}, {0x03, 0xc9, 0x90}},
    {0x1f7611, {0x0f, 0xb7, 0xff}, {0x03, 0xff, 0x90}},
};

}  // namespace

extern "C" __declspec(dllexport) BOOL __cdecl SudekiFixModInit(const SudekiFixApi* api) {
    if (!api || api->api_version != SUDEKIFIX_API_VERSION) return FALSE;
    auto* base = reinterpret_cast<unsigned char*>(GetModuleHandleW(nullptr));
    for (const Patch& p : kPatches) {
        if (memcmp(base + p.rva, p.from, 3) != 0) {
            api->log("zh-CN: unexpected code at rva %x; the font will look wrong", p.rva);
            return FALSE;
        }
    }
    for (const Patch& p : kPatches) {
        DWORD old = 0;
        if (!VirtualProtect(base + p.rva, 3, PAGE_EXECUTE_READWRITE, &old)) {
            api->log("zh-CN: cannot patch rva %x (%lu)", p.rva, GetLastError());
            return FALSE;
        }
        memcpy(base + p.rva, p.to, 3);
        VirtualProtect(base + p.rva, 3, old, &old);
    }
    FlushInstructionCache(GetCurrentProcess(), base + kPatches[0].rva, 0x40);
    api->log("zh-CN: high resolution font enabled");
    return TRUE;
}
