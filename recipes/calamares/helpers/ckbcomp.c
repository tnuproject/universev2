/* ckbcomp for Calamares' keyboard preview.
 *
 * SPDX-FileCopyrightText: 2026 The FreeTNU project
 * SPDX-License-Identifier: BSD-2-Clause
 *
 * Calamares draws its keyboard preview from the output of Debian's ckbcomp, a
 * Perl program. This one gives the part of that output the preview reads with
 * libxkbcommon, which Qt needs anyway, so that no Perl is required:
 *
 *     keycode N = PLAIN SHIFT ALTGR SHIFT+ALTGR      (N = 1..127, U+XXXX)
 *
 * It is installed in Calamares' private directory, not in the PATH.
 */
#include <stdio.h>
#include <string.h>
#include <xkbcommon/xkbcommon.h>
#include <xkbcommon/xkbcommon-keysyms.h>

static const struct { xkb_keysym_t dead; unsigned ucs; } dead_keys[] = {
	{ XKB_KEY_dead_grave, 0x60 },       { XKB_KEY_dead_acute, 0xb4 },
	{ XKB_KEY_dead_circumflex, 0x5e },  { XKB_KEY_dead_tilde, 0x7e },
	{ XKB_KEY_dead_macron, 0xaf },      { XKB_KEY_dead_breve, 0x2d8 },
	{ XKB_KEY_dead_abovedot, 0x2d9 },   { XKB_KEY_dead_diaeresis, 0xa8 },
	{ XKB_KEY_dead_abovering, 0x2da },  { XKB_KEY_dead_doubleacute, 0x2dd },
	{ XKB_KEY_dead_caron, 0x2c7 },      { XKB_KEY_dead_cedilla, 0xb8 },
	{ XKB_KEY_dead_ogonek, 0x2db },     { XKB_KEY_dead_stroke, 0x2f },
	{ XKB_KEY_dead_belowdot, 0x2d3 },   { XKB_KEY_dead_greek, 0xb5 },
	{ XKB_KEY_dead_hook, 0x2c0 },       { XKB_KEY_dead_horn, 0x31b },
};

static unsigned to_ucs(xkb_keysym_t sym)
{
	unsigned u = xkb_keysym_to_utf32(sym);

	for (size_t i = 0; !u && i < sizeof(dead_keys) / sizeof(dead_keys[0]); i++)
		if (dead_keys[i].dead == sym)
			u = dead_keys[i].ucs;
	/* the preview has room for one UTF-16 unit; control characters
	 * (Escape, Tab, Return...) have no picture */
	return u > 0x20 && u != 0x7f && u <= 0xffff ? u : 0;
}

int main(int argc, char **argv)
{
	struct xkb_rule_names names = { .rules = "evdev", .model = "pc105" };
	struct xkb_context *ctx;
	struct xkb_keymap *map;

	for (int i = 1; i < argc; i++) {
		if (!strcmp(argv[i], "-layout") && i + 1 < argc)
			names.layout = argv[++i];
		else if (!strcmp(argv[i], "-variant") && i + 1 < argc)
			names.variant = argv[++i];
		else if (!strcmp(argv[i], "-model") && i + 1 < argc)
			i++; /* pc106 only matters for Debian's console */
		else if (!strcmp(argv[i], "-option") && i + 1 < argc)
			names.options = argv[++i];
	}
	if (!names.layout) {
		fprintf(stderr, "usage: ckbcomp -layout LAYOUT [-variant VARIANT]\n");
		return 2;
	}
	ctx = xkb_context_new(XKB_CONTEXT_NO_FLAGS);
	map = ctx ? xkb_keymap_new_from_names(ctx, &names, XKB_KEYMAP_COMPILE_NO_FLAGS) : NULL;
	if (!map) {
		fprintf(stderr, "ckbcomp: no keymap for %s\n", names.layout);
		return 1;
	}
	for (unsigned code = 1; code < 128; code++) {
		xkb_level_index_t levels = xkb_keymap_num_levels_for_key(map, code + 8, 0);
		unsigned ucs[4] = { 0, 0, 0, 0 };

		for (xkb_level_index_t l = 0; l < 4 && l < levels; l++) {
			const xkb_keysym_t *syms;
			if (xkb_keymap_key_get_syms_by_level(map, code + 8, 0, l, &syms) > 0)
				ucs[l] = to_ucs(syms[0]);
		}
		printf("keycode %u =", code);
		for (int l = 0; l < 4; l++) {
			if (ucs[l])
				printf(" U+%04x", ucs[l]);
			else
				printf(" VoidSymbol");
		}
		putchar('\n');
	}
	xkb_keymap_unref(map);
	xkb_context_unref(ctx);
	return 0;
}
