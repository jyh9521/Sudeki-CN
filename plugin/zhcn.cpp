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
//
// The title screen's quit question is a constant of the executable (pushed at
// VA 0x4a23be). Its pointer is redirected to the text below. U+0020 marks the
// places where a line may break; the fonts give it no width.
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

const unsigned int kQuitPushRva = 0x0a23be;  // push offset text
const unsigned int kQuitTextRva = 0x2cb19c;
const wchar_t kQuitText[] = L"确 定 要 退 出 吗？";

bool Write(unsigned char* at, const void* data, size_t size) {
    DWORD old = 0;
    if (!VirtualProtect(at, size, PAGE_EXECUTE_READWRITE, &old)) return false;
    memcpy(at, data, size);
    VirtualProtect(at, size, old, &old);
    FlushInstructionCache(GetCurrentProcess(), at, size);
    return true;
}

// A missing quit question is not worth losing the font over, so a mismatch
// is only logged.
void PatchQuitText(unsigned char* base, const SudekiFixApi* api) {
    unsigned char* at = base + kQuitPushRva;
    const unsigned char* want = base + kQuitTextRva;
    if (at[0] != 0x68 || memcmp(at + 1, &want, 4) != 0) {
        api->log("zh-CN: quit question not found at rva %x", kQuitPushRva);
        return;
    }
    const wchar_t* text = kQuitText;
    if (!Write(at + 1, &text, 4)) api->log("zh-CN: cannot patch rva %x (%lu)", kQuitPushRva, GetLastError());
}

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
        if (!Write(base + p.rva, p.to, 3)) {
            api->log("zh-CN: cannot patch rva %x (%lu)", p.rva, GetLastError());
            return FALSE;
        }
    }
    PatchQuitText(base, api);
    api->log("zh-CN: high resolution font enabled");
    return TRUE;
}
