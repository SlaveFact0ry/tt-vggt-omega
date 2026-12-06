"""Shape constants and the token-order switch for the VGGT-Omega port (336x512, S = 1..4).

Pure Python: no torch, no ttnn. Values come from port/CONTEX.md section 6 and the
upstream vggt_omega sources @48b23c8.

TOKEN_ORDER is defined on exactly one line below (CONTEX section 4). Every row slice,
table and gather in the port is built from the helpers in this file; no other file
uses a literal 5 / 17 / 672 / 677 / 689 as a row index.
"""

IMG_H, IMG_W = 336, 512                 # only accepted input (H x W)
PATCH = 16
GRID_H, GRID_W = 21, 32
N_PATCHES = 672                         # 21*32 = exactly 21 tiles
N_CLS, N_STORAGE = 1, 4
BB_N_SPECIAL = 5                        # backbone [cls 1 + storage 4]
N_CAMERA, N_REGISTER = 1, 16
AGG_N_SPECIAL = 17                      # aggregator [camera 1 + register 16]
CAMERA_INDEX_IN_SPECIAL = 0             # order inside the special block never changes
BB_TOKENS = 677
AGG_TOKENS = 689
EMBED_DIM, NUM_HEADS, HEAD_DIM = 1024, 16, 64
CAM_DIM, CAM_HEADS, CAM_HEAD_DIM = 2048, 16, 128
DEPTH = 24
REGISTER_BLOCKS = (2, 6, 9, 14, 20)
CACHE_LAYERS = (4, 11, 17, 23)
S_VALUES = (1, 2, 3, 4)
MAX_GLOBAL_TOKENS = 4 * AGG_TOKENS      # 2756 < LARGE_SOFTMAX_N
LARGE_SOFTMAX_N = 4000
DENSE_OUT_CHANNELS = (256, 512, 1024, 1024)
DENSE_FEATURES = 256
RESIZE_HW = ((84, 128), (42, 64), (21, 32), (11, 16))   # after resize_layers 0..3
FUSED_HW = (84, 128)
DPT_UPSAMPLES = (((11, 16), (21, 32)), ((21, 32), (42, 64)), ((42, 64), (84, 128)))  # (in_hw, out_hw): 6 1-D pairs
DPT_INTERP_W = tuple((hi, wi, wo) for (hi, wi), (_, wo) in DPT_UPSAMPLES)  # ((11,16,32),(21,32,64),(42,64,128)) W-pass keys incl. vertical size
DPT_INTERP_H = tuple((hi, ho) for (hi, _), (ho, _) in DPT_UPSAMPLES)       # ((11,21),(21,42),(42,84))
SHUFFLE = 4
DENSE_RAW_C = 2 * SHUFFLE ** 2          # 32 = [proj 16 | proj_conf 16]
POSE_DIM, POSE_PAD = 9, 32
POS_EMBED_RATIO = 0.1

SPECIAL_FIRST, PATCH_FIRST = "special_first", "patch_first"
TOKEN_ORDERS = (SPECIAL_FIRST, PATCH_FIRST)
TOKEN_ORDER = SPECIAL_FIRST             # <-- THE one line (CONTEX §4). The user chooses in P-1.


def resolve_order(order=None):
    """Return `order`, or TOKEN_ORDER (read at call time) when `order` is None."""
    o = TOKEN_ORDER if order is None else order
    if o not in TOKEN_ORDERS:
        raise ValueError(f"unknown token order {o!r}; expected one of {TOKEN_ORDERS}")
    return o


def special_rows(n_special, order=None):
    """Rows of the special block in a frame of n_special + N_PATCHES rows."""
    if resolve_order(order) == SPECIAL_FIRST:
        return range(0, n_special)
    return range(N_PATCHES, N_PATCHES + n_special)


def patch_rows(n_special, order=None):
    """Rows of the patch block in a frame of n_special + N_PATCHES rows."""
    if resolve_order(order) == SPECIAL_FIRST:
        return range(n_special, n_special + N_PATCHES)
    return range(0, N_PATCHES)


def token_perm(n_special, order=None):
    """Port row j holds upstream row token_perm[j] (upstream order is [special | patch])."""
    if resolve_order(order) == SPECIAL_FIRST:
        return list(range(n_special + N_PATCHES))
    return list(range(n_special, n_special + N_PATCHES)) + list(range(n_special))


def bb_special_rows(order=None):
    return special_rows(BB_N_SPECIAL, order)


def bb_patch_rows(order=None):
    return patch_rows(BB_N_SPECIAL, order)


def agg_special_rows(order=None):
    return special_rows(AGG_N_SPECIAL, order)


def agg_patch_rows(order=None):
    return patch_rows(AGG_N_SPECIAL, order)


def camera_row(order=None):
    return agg_special_rows(order).start + CAMERA_INDEX_IN_SPECIAL
