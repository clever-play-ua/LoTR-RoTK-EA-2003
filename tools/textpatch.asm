; Multi-page text support for ROTK.exe (Intel syntax, assembled by build_textpatch.py).
;
; A glyph code is page<<8 | byte, byte = 0x80..0xFF.  Page 0 is the original
; 8-bit font.  In a string:
;   0x80..0xFF            character of the page of the current text language
;   P 0x80..0xFF          character of page P (P = 1..8, 0B, 0C, 0E, 10..1D, 1F; 1E = page 0)
;   0x0F                  zero-width place where a line may be broken
; Languages without an entry in LANGS use page 0, i.e. behave as before.
; ROTK Fix uses 0x10..0x1F alone as controller button pictures.  That still works:
; they are page prefixes only in front of a byte >= 0x80.
;
; The second half makes text sharp.  The game has two sets of font pictures, for 640
; and for 1024 pixels wide screens, and stretches them to anything else.  Here a set
; is picked by screen height from a list of any length and drawn with square pixels
; (up to 16:9, like ROTK Fix), so that one texel is one screen pixel.
;
; Addresses supplied by the build script:
;   LANGS  {u32 tag, u8 page, u8 right-to-left, u8 number of the title picture, u8 0}, a zero tag ends the list
;   TITLE  "title0", the name of that picture
;   MAIN   "main0", the name of the picture of the main menu
;   SETS   {u32 screen height the set was drawn for, u32 bit of the set in the ids of
;          its font resources}, ascending, a zero height ends the list
;   BUF    0x800 bytes for a reordered line
;   MASK, SCALEX, SCALEY  bit and scales of the set in use;  TMP  8 bytes
;   STRIKES  4 slots x 8 floats: the text sizes a font has pictures for, largest first,
;            zero = none.  Bits 13..15 of a glyph code are the index into this row.
;   SLOT   offset in STRIKES of the font being loaded
;   RING   time of the last picture of the loading ring;  ROTKFIX  "ROTKFix.dll"

; eax = page | rtl<<8 of the current text language, 0 when it has no entry
cur_lang:
    push ecx
    mov ecx, LANGS
cl_next:
    mov eax, dword ptr [ecx]
    test eax, eax
    jz cl_done
    cmp eax, dword ptr [0x562a80]
    je cl_hit
    add ecx, 8
    jmp cl_next
cl_hit:
    mov eax, dword ptr [ecx + 4]
cl_done:
    pop ecx
    ret

; CF set when eax (0..255) is a page prefix
is_prefix:
    cmp eax, 0x20
    jae ip_no
    push ecx
    mov ecx, 0xffff59fe
    bt ecx, eax
    pop ecx
    ret
ip_no:
    clc
    ret

; edx = text object, esi = font: eax = index of the smallest pictures that need no
; enlarging, << 13
strike:
    push ecx
    push edx
    mov edx, dword ptr [edx + 0x7c]
    and edx, 0x7fffffff
    mov ecx, dword ptr [0x56d628]
    xor eax, eax
st_font:
    cmp esi, dword ptr [ecx + eax*4 + 0xc]
    je st_known
    inc eax
    cmp eax, 0x4
    jb st_font
    xor eax, eax
    jmp st_done
st_known:
    shl eax, 0x5
    lea ecx, [eax + STRIKES]
    xor eax, eax
    sub edx, 0x4000
st_next:
    cmp eax, 0x7
    jae st_shift
    cmp dword ptr [ecx + eax*4 + 4], edx
    jl st_shift
    cmp dword ptr [ecx + eax*4 + 4], 0x0
    je st_shift
    inc eax
    jmp st_next
st_shift:
    shl eax, 0xd
st_done:
    pop edx
    pop ecx
    ret

; eax = glyph code, esi = font: eax = glyph or 0
search:
    push ebx
    push ecx
    push edx
    push edi
    mov edx, dword ptr [esi + 0x40c]
    mov edi, dword ptr [esi + 0x410]
g_loop:
    cmp edx, edi
    jae g_miss
    mov ebx, edi
    sub ebx, edx
    shr ebx, 0x5
    shl ebx, 0x4
    add ebx, edx
    movzx ecx, word ptr [ebx]
    cmp eax, ecx
    je g_hit
    ja g_right
    mov edi, ebx
    jmp g_loop
g_right:
    lea edx, [ebx + 0x10]
    jmp g_loop
g_hit:
    sub ebx, dword ptr [esi + 0x40c]
    shr ebx, 0x2
    lea eax, [ebx + ebx*4]
    lea eax, [eax*2]
    add eax, dword ptr [esi + 0x410]
    jmp g_popped
g_miss:
    xor eax, eax
g_popped:
    pop edi
    pop edx
    pop ecx
    pop ebx
    ret

; ecx -> character, esi = font, edx = text object
; eax = glyph or 0, ecx -> last byte of the character
; A font need not have a character in all sizes: the next larger picture is taken, then a smaller one.
glyph:
    push edi
    movzx eax, byte ptr [ecx]
    cmp eax, 0x80
    jae g_default
    call is_prefix
    jnc g_strike
    movzx edi, byte ptr [ecx + 1]
    cmp edi, 0x80
    jb g_strike
    inc ecx
    cmp eax, 0x1e
    jne g_code
    xor eax, eax
    jmp g_code
g_default:
    mov edi, eax
    call cur_lang
    movzx eax, al
g_code:
    shl eax, 0x8
    or eax, edi
g_strike:
    mov edi, eax
    call strike
    push ebx
    mov ebx, eax
g_larger:
    test ebx, ebx
    jz g_base
    mov eax, ebx
    or eax, edi
    call search
    test eax, eax
    jnz g_done
    sub ebx, 0x2000
    jmp g_larger
g_base:
    mov eax, edi
    cmp eax, 0x100
    jae g_far
    mov eax, dword ptr [esi + eax*4 + 0xc]
    jmp g_done
g_far:
    call search
    test eax, eax
    jnz g_done
g_smaller:
    add ebx, 0x2000
    cmp ebx, 0x10000
    jae g_done
    mov eax, ebx
    or eax, edi
    call search
    test eax, eax
    jz g_smaller
g_done:
    pop ebx
    pop edi
    ret

; ---- hooks ------------------------------------------------------------------

; 0049b856: codes above 0xFF must not go into the 256-entry pointer table
hook_load:
    cmp edi, 0x100
    jae hl_skip
    mov dword ptr [esi + edi*4 + 0xc], edx
hl_skip:
    mov edx, dword ptr [ebp - 0x4]
    jmp 0x49b85d

; 0049c136: text width
hook_measure:
    call glyph
    jmp 0x49c13d

; 0049c7f0: draw one character
hook_draw:
    cmp al, 0xf
    je hd_skip
    push esi
    mov edx, esi
    mov esi, ebp
    mov ecx, dword ptr [esp + 0x28]
    call glyph
    mov dword ptr [esp + 0x28], ecx
    mov edi, eax
    mov al, byte ptr [ecx]
    pop esi
    jmp 0x49c7f7
hd_skip:
    jmp 0x49c8c1

; 0049c7e2: start of a line; right-to-left languages get it in visual order
hook_line:
    call cur_lang
    test ah, ah
    jz hs_go
    call reorder
    mov dword ptr [esp + 0x24], edi
hs_go:
    mov al, byte ptr [edi]
    test al, al
    jz hs_end
    jmp 0x49c7ec
hs_end:
    jmp 0x49c8d4

; 0049c961: 0x0F is a break opportunity like a space
hook_wrap:
    mov al, byte ptr [ebx]
    mov byte ptr [esp + 0x24], al
    cmp al, 0xf
    je hw_break
    cmp al, 0x20
    jmp 0x49c969
hw_break:
    jmp 0x49c977

; 0049cb60: characters swallowed at a line break
hook_skip:
    cmp al, 0x20
    je hk_yes
    cmp al, 0xa
    je hk_yes
    cmp al, 0xf
    je hk_yes
    jmp 0x49cb70
hk_yes:
    jmp 0x49cb68

; 0049ca78: breaking inside a word must not separate a prefix from its byte
hook_split:
    test ah, 0x41
    jp hp_no
    movzx eax, byte ptr [edi + esi - 0x1]
    call is_prefix
    jnc hp_yes
    cmp byte ptr [esp + 0x24], 0x80
    jae hp_no
hp_yes:
    jmp 0x49ca8b
hp_no:
    jmp 0x49ca7d

; ---- sharp fonts ------------------------------------------------------------

; 004a6170: choose the font set for the screen: the first one at least as high as it.
; ebx = resource id of the font that is about to be loaded
hook_select:
    movzx ecx, word ptr [0x569c28]
    test ecx, ecx
    jnz ss_height
    mov ecx, 0x300
ss_height:
    mov edx, SETS
ss_next:
    cmp dword ptr [edx], ecx
    jae ss_found
    cmp dword ptr [edx + 8], 0x0
    je ss_found
    add edx, 0x8
    jmp ss_next
ss_found:
    mov eax, dword ptr [edx + 4]
    mov dword ptr [MASK], eax
    ; the screen is 512 x 448 units: scale y = 448 / set height,
    ; scale x = 512 * height / (set height * width), width not above 16:9
    movzx eax, word ptr [0x569c24]
    lea eax, [eax + eax*8]
    test eax, eax
    jz ss_wide
    shl ecx, 0x4
    cmp eax, ecx
    jbe ss_width
    mov eax, ecx
ss_width:
    shr ecx, 0x4
    jmp ss_scale
ss_wide:
    lea eax, [ecx + ecx*2]
    shl eax, 0x2
ss_scale:
    mov dword ptr [TMP], eax
    imul ecx, ecx, 0x1200
    mov dword ptr [TMP + 4], ecx
    fild dword ptr [TMP + 4]
    fidiv dword ptr [TMP]
    fidiv dword ptr [edx]
    mov eax, ebx
    and eax, 0x3
    shl eax, 0x5
    mov dword ptr [SLOT], eax
    fdiv dword ptr [eax + STRIKES]
    fstp dword ptr [SCALEX]
    mov dword ptr [TMP], 0x1c0
    fild dword ptr [TMP]
    fidiv dword ptr [edx]
    fdiv dword ptr [eax + STRIKES]
    fstp dword ptr [SCALEY]
    ret

; 0049bca3: the font esi is loaded with the scale of its largest pictures; bring the
; other ones to the same measure
hook_strikes:
    mov ecx, dword ptr [esi + 0x40c]
    mov edx, dword ptr [esi + 0x410]
    mov edi, edx
    mov ebx, dword ptr [SLOT]
sk_next:
    cmp ecx, edi
    jae sk_done
    movzx eax, word ptr [ecx]
    shr eax, 0xd
    jz sk_skip
    fld dword ptr [ebx + STRIKES]
    lea eax, [ebx + eax*4]
    fdiv dword ptr [eax + STRIKES]
    fld dword ptr [edx]
    fmul st(0), st(1)
    fstp dword ptr [edx]
    fld dword ptr [edx + 4]
    fmul st(0), st(1)
    fstp dword ptr [edx + 4]
    fld dword ptr [edx + 0x18]
    fmul st(0), st(1)
    fstp dword ptr [edx + 0x18]
    fld dword ptr [edx + 0x1c]
    fmul st(0), st(1)
    fstp dword ptr [edx + 0x1c]
    fmul dword ptr [edx + 0x20]
    fstp dword ptr [edx + 0x20]
sk_skip:
    add ecx, 0x10
    add edx, 0x28
    jmp sk_next
sk_done:
    ; ROTK Fix asks Windows at every character whether the font can be read (VirtualQuery).  The answer includes
    ; the size of the memory that follows with the same protection, 50 MB of pictures in the menus, and Windows
    ; counts it page by page: 25 frames per second.  A protection of its own ends the count at once.
    push TMP
    push 0x40
    push 0x464
    push esi
    call dword ptr [0x535138]
    mov eax, dword ptr [esi + 0x438]
    jmp 0x49bca9

; 0049ccb7: st0 = y, st1 = x of a character, 0..1 across the screen.  The original
; rounds to a pixel edge; Direct3D 8 samples the picture right when it is drawn half a
; pixel before that.  The quarter makes all characters of a line round the same way.
hook_round:
    movzx edx, word ptr [0x569c28]
    call round
    fxch
    movzx edx, word ptr [0x569c24]
    call round
    fxch
    jmp 0x49cd09
round:
    push edx
    fimul dword ptr [esp]
    push 0x3e800000
    fadd dword ptr [esp]
    frndint
    mov dword ptr [esp], 0x3f000000
    fsub dword ptr [esp]
    pop edx
    fidiv dword ptr [esp]
    pop edx
    ret

; ---- right-to-left ----------------------------------------------------------

; esi -> character: eax = class (0 neutral, 1 left-to-right, 2 right-to-left), ecx = bytes
classify:
    mov ecx, 0x1
    movzx eax, byte ptr [esi]
    cmp al, 0x80
    jae c_rtl
    call is_prefix
    jnc c_ascii
    cmp byte ptr [esi + 1], 0x80
    jb c_neutral
    inc ecx
    cmp al, 0x6
    jne c_ltr
    cmp byte ptr [esi + 1], 0xc0
    jae c_ltr
c_rtl:
    mov eax, 0x2
    ret
c_ascii:
    cmp al, 0x30
    jb c_neutral
    cmp al, 0x39
    jbe c_ltr
    or al, 0x20
    cmp al, 0x61
    jb c_neutral
    cmp al, 0x7a
    ja c_neutral
c_ltr:
    mov eax, 0x1
    ret
c_neutral:
    xor eax, eax
    ret

; edi = line -> edi = the line in visual order.  Lines without right-to-left
; characters and lines that do not fit the buffer are returned unchanged.
reorder:
    pushad
    mov esi, edi
    xor ebx, ebx
r_scan:
    cmp byte ptr [esi], 0x0
    je r_scanned
    call classify
    cmp eax, 0x2
    jne r_scan1
    inc ebx
r_scan1:
    add esi, ecx
    jmp r_scan
r_scanned:
    sub esi, edi
    test ebx, ebx
    jz r_same
    cmp esi, 0x7ff
    ja r_same
    lea edx, [esi + BUF]
    mov byte ptr [edx], 0x0
    mov esi, edi
r_next:
    cmp byte ptr [esi], 0x0
    je r_done
    call classify
    cmp eax, 0x1
    je r_run
    sub edx, ecx
    mov al, byte ptr [esi]
    cmp ecx, 0x1
    jne r_two
    cmp al, 0x28
    je r_flip1
    cmp al, 0x29
    je r_flip1n
    cmp al, 0x5b
    je r_flip2
    cmp al, 0x5d
    je r_flip2n
    jmp r_put
r_flip1:
    mov al, 0x29
    jmp r_put
r_flip1n:
    mov al, 0x28
    jmp r_put
r_flip2:
    mov al, 0x5d
    jmp r_put
r_flip2n:
    mov al, 0x5b
r_put:
    mov byte ptr [edx], al
    inc esi
    jmp r_next
r_two:
    mov ax, word ptr [esi]
    mov word ptr [edx], ax
    add esi, 0x2
    jmp r_next
r_run:
    mov ebx, esi
r_run1:
    add esi, ecx
    cmp eax, 0x1
    jne r_run2
    mov ebp, esi
r_run2:
    cmp byte ptr [esi], 0x0
    je r_runend
    call classify
    cmp eax, 0x2
    jne r_run1
r_runend:
    mov ecx, ebp
    sub ecx, ebx
    sub edx, ecx
    mov esi, ebx
    mov edi, edx
    rep movsb
    jmp r_next
r_done:
    mov dword ptr [esp], edx
r_same:
    popad
    ret

; Size of a mip level when a texture is loaded: u16 at +4 in units of 16 bytes.  The
; u16 at +6 is FFFF in all files of the game; any other value is the upper half of the
; size, so that pictures may be larger than 1 MB.
hook_texture:
    movzx ecx, word ptr [eax + 0x4]
    cmp word ptr [eax + 0x6], 0xffff
    je t_done
    mov ecx, dword ptr [eax + 0x4]
t_done:
    mov edx, dword ptr [eax]
    push 0x4ae932
    ret

; ---- title picture ---------------------------------------------------------

; 004e5811: ecx = name of background picture eax.  Number 7 is the title "layer1", number 9 the main
; menu "mainback"; languages with a number n in LANGS have their own ones, "title<n>" and "main<n>".
hook_title:
    mov ecx, dword ptr [eax*4 + 0x56d870]
    cmp eax, 0x7
    je ht_own
    cmp eax, 0x9
    jne ht_go
ht_own:
    push eax
    call cur_lang
    shr eax, 0x10
    jz ht_same
    add al, 0x30
    mov byte ptr [TITLE + 5], al
    mov byte ptr [MAIN + 4], al
    mov ecx, TITLE
    cmp byte ptr [esp], 0x7
    je ht_same
    mov ecx, MAIN
ht_same:
    pop eax
ht_go:
    jmp 0x4e5818

; ---- list of the combos ----------------------------------------------------

; Instead of "call 0x4f2b50", which places the rows of the list from left to right.  On the stack:
; the rows (5 pointers each: name and up to 4 buttons, 0 = none) and their number.  In a
; right-to-left language the first button has to be the right one.
hook_combos:
    pushad
    call cur_lang
    test ah, ah
    jz hc_go
    mov esi, dword ptr [esp + 0x20]
    mov ecx, dword ptr [esp + 0x24]
hc_row:
    dec ecx
    js hc_go
    lea edi, [esi + 4]
    lea ebx, [esi + 16]
    add esi, 20
hc_last:
    cmp dword ptr [ebx], 0
    jne hc_swap
    sub ebx, 4
    cmp ebx, edi
    ja hc_last
hc_swap:
    cmp ebx, edi
    jbe hc_row
    mov eax, dword ptr [edi]
    mov edx, dword ptr [ebx]
    mov dword ptr [edi], edx
    mov dword ptr [ebx], eax
    add edi, 4
    sub ebx, 4
    jmp hc_swap
hc_go:
    popad
    call 0x4f2b50
    jmp 0x4f2eef

; ---- loading ---------------------------------------------------------------

; Two loops load a level: 4e14f0 its file, 4e3460 the parts that follow.  Both handle the 64 KB blocks that have
; been read (4e10c0) and then call esi, which draws the ring and waits for the screen.  So a file of 120 MB took
; half a minute however fast the disk.  Here the ring is drawn 40 ms after the last time, and the loops go on
; reading in between.
ring:
    call dword ptr [0x5351b0]
    sub eax, dword ptr [RING]
    cmp eax, 0x28
    jb r_wait
    push dword ptr [esp + 0x8]
    push dword ptr [esp + 0x8]
    call esi
    add esp, 0x8
    push eax
    call dword ptr [0x5351b0]
    mov dword ptr [RING], eax
    pop eax
    ret
r_wait:
    push 0x0
    call dword ptr [0x535090]
    mov al, 0x1
    ret

; 004e1546
hook_ring:
    push eax
    push edi
    call ring
    add esp, 0x8
    jmp 0x4e154d

; 004e34d8
hook_ring2:
    push edi
    call ring
    mov bl, al
    jmp 0x4e34dd

; 004dfc94: edi = header of a resource, for which the original is about to take memory.  Fonts for other screen
; heights are left out; they would take 90 MB of the 2 GB a 32-bit program has.  The file is read again before
; every level, so another height gets its fonts as before.
hook_header:
    cmp dword ptr [edi + 0x18], 0x666f6e74
    jne hh_take
    cmp word ptr [0x569c28], 0x0
    je hh_take
    push ebx
    mov ebx, dword ptr [edi + 0x1c]
    call hook_select
    pop ebx
    mov eax, dword ptr [MASK]
    test dword ptr [edi + 0x1c], eax
    jnz hh_take
    jmp 0x4dfd6c
hh_take:
    cmp dword ptr [edi + 0x34], 0x4
    mov word ptr [edi + 0x16], 0x0
    jmp 0x4dfc9e

; ---- effects of the menus --------------------------------------------------

; 004f9d94: st0 = x of an effect, 0..1 across the screen, which becomes a place in the world for a 4:3 screen.
; ROTK Fix widens the world to the screen, but stretches the flat pictures and texts up to 16:9, so the glow
; of a chosen button stood beside it.  Moves it back by the same measure.
hook_effect:
    pushad
    push ROTKFIX
    call dword ptr [0x5350b8]
    test eax, eax
    jz he_go
    movzx ecx, word ptr [0x569c28]
    movzx eax, word ptr [0x569c24]
    lea eax, [eax + eax*2]
    shl ecx, 0x2
    cmp eax, ecx
    jbe he_go
    lea edx, [eax + eax*2]
    shr edx, 0x2
    cmp edx, ecx
    jbe he_scale
    mov eax, 0x4
    mov ecx, 0x3
he_scale:
    push 0x3f000000
    fsub dword ptr [esp]
    push eax
    fimul dword ptr [esp]
    mov dword ptr [esp], ecx
    fidiv dword ptr [esp]
    pop eax
    fadd dword ptr [esp]
    pop eax
he_go:
    popad
    mov dword ptr [esp + 0x14], ecx
    mov dword ptr [esp + 0x18], edx
    jmp 0x4f9d9c
