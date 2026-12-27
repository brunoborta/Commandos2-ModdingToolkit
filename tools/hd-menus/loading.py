"""HD loading screens: the burning fuse, and the pictures of the missions that gain colour."""

from pathlib import Path

import cv2
import numpy as np

import background
import missions
import players
import screens
from background import u8
from players import smooth
from screens import CREAM

SPARKS = range(6, 15)
SOURCES = {
    ("SAVELOAD", 0): "5830d2252f7ae386c7eed41f6529d1bccd1ee019234d658ce07730f5cac2ad0f",
    ("SAVELOAD", 1): "b118ac25c43e16d466b60a002b847aae09ce5c35a043c65ba3645d9110b34fde",
    ("SAVELOAD", 4): "32760efa73688e5a1f3d0fbcbe657e5d46e5d63730ddea4fdec3efc58fe144f5",
    ("SAVELOAD", 5): "e65ea81b503c1ffb1b31a135b6b620d14c57b2723742920836d3d4ae2922d825",
    ("SAVELOAD", 6): "151c29f17f9bcf5fbccaa6accbb58706600f89328fba8eef73fdaa17830af114",
    ("SAVELOAD", 7): "159102cc75f86cca14a42ace17c220006319e0ad9d4dfe48fb1fa7f2aba80e66",
    ("SAVELOAD", 8): "b8497999903eabdf08cceeb1b93105b322e37fc0c1ed424fa1ef3712b989acf9",
    ("SAVELOAD", 9): "1b86f13a1ff3ed70ee29ebd4877f4fed554443bfb6314bb53a9fb77ba09895ad",
    ("SAVELOAD", 10): "5ae3b9899508b9064583442f7732e16b2c1d26916c6809a56d5f14a59673f769",
    ("SAVELOAD", 11): "82e0ea11ba3209fb81be0d2f273ce2838c8a9dcd48bd0a8bb518e4238ad4c3ad",
    ("SAVELOAD", 12): "b182d1311308f8edfd4165e13fa8cd6647276f55e4e8ac7ca69cbeb9dcd3b5bc",
    ("SAVELOAD", 13): "7e4d48ccc3e92f575aaa4e36427430cabb0436436cfc82f2f236f5595a8d391e",
    ("SAVELOAD", 14): "71a7289c32df141ccf3f127d8984e9ac14932930e90695bf416e025d29278db1",
    ("PROGRESO2_BU", 0): "9a3a3e02c054dd264b9c1bca510329bb5de3b80592a1edc2ae3d71f941916591",
    ("PROGRESO2_BU", 1): "c18aa1f519b4746509a2d87fb3912f11d03de245fdf7330a5ad47a411a974797",
    ("PROGRESO2_BU", 2): "ccaa9a4a14a6172a7856c9432d47c2b09ad3b24eda0cd69dd37f5020bebacfff",
    ("PROGRESO2_BU", 3): "bb385cf17afa5f7f9b06cd9d09448cf15c810428b1efd1955b32512a008c5747",
    ("PROGRESO2_BU", 4): "5de6a14d263c26643ae7a164e2df7135b3216f605144c2e51a672789f575b959",
    ("PROGRESO2_BU", 5): "4b12efffb2bcabeb15fa97ae7d870fdc24becab108105e7139163e9ed84e9ac6",
    ("PROGRESO2_BU", 6): "58fdf302bbe74578d39fe6d9c7606cfda5f668931cf69fda26b094bdde684305",
    ("PROGRESO2_BU", 7): "0791726173e79ac4ea73d3913ddbdb4404786a1b65e2f2aaa295ff7ff63f8f9a",
    ("PROGRESO2_BU", 8): "9cc77bcf6ea117831883af02cdbd00f88b2bcb56ceb352262e2c6e04dc481e6f",
    ("PROGRESO2_CZ", 0): "6f5a6ae995d3b0495e6aa215756dfca9ab57029f15b5e0b63674b6e0d5162b87",
    ("PROGRESO2_CZ", 1): "b8ea0ade23f054b5814fed79c84440e7e0cbab58b0caf2ed4773ce5d0e1a0a2d",
    ("PROGRESO2_CZ", 2): "66d295f2a7e0b56b91085fad600db0fc0b7ecb9d2e10ee43a6b97bbe2b6b89c7",
    ("PROGRESO2_CZ", 3): "69afa98f5d571e4e5d5b86adaba221a680af12e9689c259d7360660029519d7d",
    ("PROGRESO2_CZ", 4): "2ccf59ed739ddcb877b8a20e243df0dddcc1f9725d9d4468f2b3ce3dc8c8cb0a",
    ("PROGRESO2_CZ", 5): "c476b6729485c2831e3872fbd19a2658212d2745bb48a37623c57eeafc0d194c",
    ("PROGRESO2_HL", 0): "fa3a6a33b3cb8772cddf3ffbfd95958c140bab8e5934c0343b7a20cf156ba587",
    ("PROGRESO2_HL", 1): "925a0a02bb11b7b9b1080ae0d3f54cd8234c80958598821e7c497c3b52e67e27",
    ("PROGRESO2_HL", 2): "850f5f8bf4a96d8e39a4fafee955eb99f4e2ecdcc3a23fbb10783ace06cde682",
    ("PROGRESO2_HL", 3): "4d267030a835fe52b629cdd74a1fdcb91f047cba4fb99a2bb6ec1d385a420375",
    ("PROGRESO2_HL", 4): "72c4058f98db2a17e302cc0719b24d2f88d625fa5fc0f7bdd17f66a5b46caf37",
    ("PROGRESO2_HL", 5): "1347e5717b8a3dad44352fc8664b53a2418bfea6f21302412939800fa8d8b057",
    ("PROGRESO2_IS", 0): "d156388a8b54ee23577bbc1c68aae2f5ca06c98f3b854af64980972dfc265bac",
    ("PROGRESO2_IS", 1): "435a71816001652104431b8e761194d471e6ad32a12dc8c088e3844d91bf4b85",
    ("PROGRESO2_IS", 2): "3954eae666aa190bdc8bf31516de95b9ad6a523b882b2e3d5ca2fc533f96f7a2",
    ("PROGRESO2_IS", 3): "caaf96b3d580fb282874a38902cfda711dbbe1e24276841824a1512593328237",
    ("PROGRESO2_IS", 4): "7516bfc4110f73f04cba4c9746d464e1484301dddb387ba466dd4cef46c488a1",
    ("PROGRESO2_IS", 5): "b793c8cf83d916114fa6eb04015bdf1f58e4c70464ca613cf3ed1cffd642b433",
    ("PROGRESO2_KW", 0): "c312837e375577a147e9283a34bebe2e0506016996156210a469b5c38d5664b6",
    ("PROGRESO2_KW", 1): "25746cae887f52e12657d0d9c502449c3a788aa44fcbf3333bda2b6630f713e7",
    ("PROGRESO2_KW", 2): "6ce8cd6e4d35d63f77cf112659771354bb5cd7f8d8a9791cc74115f7c44aea74",
    ("PROGRESO2_KW", 3): "86758192af995453521d5a6a27971e53f68cb31257aa83769752e3a0e51075b8",
    ("PROGRESO2_PA", 0): "734ca0b89b4b08b6b154f15d33680c2f53e5f9a156b7a73850f4850e6c29b58c",
    ("PROGRESO2_PA", 1): "961b5cbe105ec52dd841d1014eab8f56f63140a26e18bca16586dc7e064bc7df",
    ("PROGRESO2_PA", 2): "8ffeb710fce6bb71a55992ed542e10e0dc82a053647549fa3d63ad3ae41b2e37",
    ("PROGRESO2_PA", 3): "f58bd8eaf07837152665382ceaa8ddc825ed8d9445fdce8dee7a76aae2d4d450",
    ("PROGRESO2_PA", 4): "cceffa87c220f568b38abc7c6a19b6966fd2a5133d8e8656fc240557690ae43d",
    ("PROGRESO2_PA", 5): "c6e0dfeafc9b2d9376c013ce876cdb5ee168165f27294022490acd87463ba3ee",
    ("PROGRESO2_PA", 6): "d21442703fe5fe343bc735c275194ed47211d3f3fed5cf9a625b563ecac8c385",
    ("PROGRESO2_PT", 0): "d00472481b6154c1a2573131b37ea6a35da8d28f53faf6823ee2edc76a84dc6a",
    ("PROGRESO2_PT", 1): "a323642c9668823f7b92ca286172564e08cccfde763f31e9f488663f140f2226",
    ("PROGRESO2_PT", 2): "23134e22e13235b0369d2b6883372533a047478666b6c62d642b3ab6cdbcc1ae",
    ("PROGRESO2_PT", 3): "e7f30d3042d76f295895772f29e13c3aa599af2ed6bcd9159bfb01586ba1bd0e",
    ("PROGRESO2_PT", 4): "62f8cb2585e9089512f0c79d16f356de67cb098f436bf593e7150ccbe8ee8a05",
    ("PROGRESO2_RY", 0): "1c1f73a481af380af8d9830aa2c56d7c3cc397a19de92a4b7c9359a0fbb0ad5f",
    ("PROGRESO2_RY", 1): "d895ee4207e372e85af3bfbee4a27f3f6640359a1aa585b1dd7038273c056d76",
    ("PROGRESO2_RY", 2): "c1f74593dab5364ebc3f1bee6f34da4080c8838b14d398428a6ef22e5228ccd3",
    ("PROGRESO2_RY", 3): "0fbdfede410b75abd985c6720b5a5d83186776ddda4aa28a0d4f212be99ebab7",
    ("PROGRESO2_RY", 4): "01f1100e7411e0198bb40ef413e23a4973a29e1bd9921c2b1bc7d1cf64855d4e",
    ("PROGRESO2_RY", 5): "c04ee1bbed6debf9d3892c0e081ffb48d1a1ec2856f5aa30f731339a2984638d",
    ("PROGRESO2_RY", 6): "d6131e6c3a313f5e0d834958fc1949f18fc85d90022a4439e353c913ae12f3df",
    ("PROGRESO2_SB", 0): "f0751fd5feee2171ddc78dc19d2d18da57796276bf8fe8f5cf24521781309f2c",
    ("PROGRESO2_SB", 1): "c427264a126d8849cb0809d732bcbbfa332c1f48e6661b4c4faf120cd210317d",
    ("PROGRESO2_SB", 2): "359cc71312a6bbbed2a62774bbfc12d3f98ef597d413ec0ecd3a9aa6fde709c2",
    ("PROGRESO2_SB", 3): "012b83984cab30582683d24f2bece6e02dda567ce1b0a651216fc0c3f7e4006c",
    ("PROGRESO2_SB", 4): "68ebcaceb420001f9e15d399c37c948a16ca2256d4fb48da75e839013a9b5c3b",
    ("PROGRESO2_SB", 5): "0f0271b0cbe5292cbd57c0d42033d5489322b071d137332722bb68743c1ed684",
    ("PROGRESO2_SB", 6): "6e473aaa505effdcc67ee4c8730b7d5967c5ff50e2ea3f6c60a3433b801ddac8",
    ("PROGRESO2_SB", 7): "dea1063cee08df0bc5802240d8507fba28ae9042d831f918a889b33bc6a329f2",
    ("PROGRESO2_SB", 8): "5aadabdd88226a74af73ea4bfd4d1103f6a1707150534b0ed037f8c815deba00",
    ("PROGRESO2_SB_NOCTURNA", 0): "31c1263b9750810ad99c3688e953dacb391fb19067e389b0ed38b6ca4be3dc42",
    ("PROGRESO2_SB_NOCTURNA", 1): "7fdc4a7e349a2e4720d50e97cb087f36475131f6492d09f6a14321df72ddbff3",
    ("PROGRESO2_SB_NOCTURNA", 2): "af81064c6d50a8c1665111ec0273ef7613c7fbe800249db110ba03df2eeb83dd",
    ("PROGRESO2_SB_NOCTURNA", 3): "e3f0487e03989cdc57688e7b2a0ca90d93e53fab025fb37d45540fef060c0eb3",
    ("PROGRESO2_SB_NOCTURNA", 4): "2d2913646747996d5e579fc3917a7d7c59954341bea7d6c10d4a30bafb69efc9",
    ("PROGRESO2_SB_NOCTURNA", 5): "21644caaac3ad725ccb47d4efdaf873d6065b7a0d12c6911f6c5c8f0f12d2932",
    ("PROGRESO2_SB_NOCTURNA", 6): "ec04b59abfa2db1b01556d273250a4ade51e651e63ef965c91272dbedf6db111",
    ("PROGRESO2_SB_NOCTURNA", 7): "5a8881e93934359d9de24ac3117b8b56014c0c6969161dba641c9aca194f57cb",
    ("PROGRESO2_SB_NOCTURNA", 8): "6f2a45b1fbb386d58cc8d6d336e63e348323d268e6ccc5b5cfea796f6201f904",
}
SHAPES = {("SAVELOAD", 1): (27, 333), ("SAVELOAD", 4): (18, 640), ("SAVELOAD", 5): (7, 635)}
SHAPES |= {("SAVELOAD", i): (106, 100) for i in SPARKS}
MISSIONS = sorted({name for name, _ in SOURCES} - {"SAVELOAD"})
FOLDERS = {"SAVELOAD": "INTERFAZ"} | {name: f"MISIONES/{name.split('_')[1]}" for name in MISSIONS}
W, H, CX = 1920, 1080, 960
SCALE = 3  # the pictures keep their shape: 640 columns make 1920
PHOTO = 246  # rows of the sunset
TITLE_Y, TEXT_Y, BAR_Y = 782, 880, 985
BAR = 334, 384  # rows of the dynamite and the empty bar, and their middle
BAR_MID = 360
TUBE, TUBE_ROWS = (200, 505), (352, 371)
FUSE = 176, 347  # in the game
TOP = 54  # first row of a mission's picture that is used, without the black bands
NAME_Y, NAME_SIZE = 966, 46


def enlarge(picture, upscale, scale=SCALE):
    h, w = picture.shape[:2]
    pad = max(0, 40 - h)  # the network needs more rows than the bars have
    big = missions.blend(upscale(np.pad(picture, ((pad, pad), (0, 0), (0, 0)))))[pad * 4 : (pad + h) * 4]
    big = cv2.resize(big, (w * scale, h * scale), interpolation=cv2.INTER_AREA)
    return big + (big - cv2.GaussianBlur(big, (0, 0), 1.4)) * 0.35


def cover(alpha):
    h, w = alpha.shape
    big = cv2.resize(alpha.astype(np.float32) / 255, (w * SCALE, h * SCALE), interpolation=cv2.INTER_CUBIC)
    return np.clip((big - 0.5) * 1.6 + 0.5, 0, 1)[..., None]


def build_fuse(root, frames, upscale):
    """normal.bmp is LOADING and hover.bmp SAVING; the game's own progress burns the fuse"""
    picture = frames["SAVELOAD", 0][..., :3]
    canvas = np.zeros((H, W, 3), np.float32)
    canvas[: PHOTO * SCALE] = enlarge(u8(background.descan(picture[:PHOTO])), upscale)
    canvas[: PHOTO * SCALE] *= smooth((PHOTO * SCALE - np.arange(PHOTO * SCALE)) / 40)[:, None, None]
    y0, y1 = BAR
    row = BAR_Y - (BAR_MID - y0) * SCALE
    tube = np.interp(np.arange(TUBE[1] - TUBE[0]), (0, 180, TUBE[1] - TUBE[0]), (20, 20, 4))
    canvas[row : row + (y1 - y0) * SCALE] = enlarge(picture[y0:y1], upscale)
    # The inside of the bar is dithered, with crumbs of the fuse: draw it plain.
    a, b = TUBE_ROWS
    canvas[row + (a - y0) * SCALE : row + (b - y0) * SCALE, TUBE[0] * SCALE : TUBE[1] * SCALE] = np.repeat(
        tube, SCALE
    )[None, :, None]

    x, y = FUSE[0] * SCALE, BAR_Y + (FUSE[1] - BAR_MID) * SCALE
    fuse = frames["SAVELOAD", 1]
    h, w = fuse.shape[0] * SCALE, fuse.shape[1] * SCALE
    thread = enlarge(fuse[..., :3] * (fuse[..., 3:] > 0), upscale)
    k = np.clip((thread.max(2, keepdims=True) - 24) / 40, 0, 1)  # without the dark halo
    strip = canvas[y : y + h, x : x + w] * (1 - k) + thread * k
    sparks = np.vstack([enlarge(frames["SAVELOAD", i][..., :3], upscale) for i in SPARKS])

    screens.paper = np.zeros((H, W, 3), np.float32)
    pictures = []
    for text in ("LOADING, PLEASE WAIT...", "SAVING, PLEASE WAIT..."):
        screens.rng = np.random.default_rng(11)
        img = canvas.copy()
        screens.write(img, "COMMANDOS 2", CX, TITLE_Y, 78, 9, (236, 220, 198))
        screens.write(img, text, CX, TEXT_Y, 34, 5, CREAM)
        pictures.append(u8(img))
    out = Path(root, "loading")
    out.mkdir()
    screens.save(out / "fuse.bmp", u8(strip))
    screens.save(out / "spark.bmp", u8(sparks))
    text = players.layout((W, H), [])
    text += f"\n[loading]\nfuse={x},{y},{x + w},{y + h}\nspark={100 * SCALE},{106 * SCALE},{len(SPARKS)}\n"
    players.write_files(out, pictures, text)


def build_mission(root, name, frames, upscale):
    """normal.bmp is the grey picture, hover.bmp the colour one, and order.bmp says
    with which layer each pixel turns from one to the other. Returns the colour one
    without the bar."""
    layers = [frames[k] for k in sorted(SOURCES) if k[0] == name]
    grey, colour = layers[0][..., :3], layers[0][..., :3].copy()
    order = np.ones((H, W), np.uint8)
    window = slice(40, 437)
    lit = np.where(grey[window].max((0, 2)) > 20)[0]  # some have black columns at the sides
    x0, x1 = lit[0] * SCALE, (lit[-1] + 1) * SCALE
    y0 = TOP * SCALE
    y1 = y0 + round((x1 - x0) * H / W)

    def crop(big):
        return cv2.resize(big[y0:y1, x0:x1], (W, H), interpolation=cv2.INTER_CUBIC)

    for layer in layers[1:]:
        k = layer[..., 3] > 127
        colour[k] = layer[..., :3][k]
    for i in range(len(layers) - 1, 0, -1):
        order[crop(cover(layers[i][..., 3])) > 0.5] = i

    y = np.arange(H, dtype=np.float32)[:, None, None]
    shade = 1 - 0.72 * smooth((y - 800) / 190)
    frame = enlarge(frames["SAVELOAD", 4][..., :3], upscale)
    fill = enlarge(frames["SAVELOAD", 5][..., :3], upscale)
    pictures = []
    for picture in (grey, colour):
        big = np.zeros((480 * SCALE, W, 3), np.float32)
        big[window.start * SCALE : window.stop * SCALE] = enlarge(picture[window], upscale)
        scene = crop(big)
        img = scene * shade
        img[H - frame.shape[0] :] = frame
        pictures.append(u8(img))
    out = Path(root, f"loading-{name.removeprefix('PROGRESO2_').lower()}")
    out.mkdir()
    screens.save(out / "order.bmp", order)
    screens.save(out / "fill.bmp", u8(fill))
    top = H - frame.shape[0] + 7 * SCALE
    text = players.layout((W, H), [], NAME_SIZE)
    text += f"\n[loading]\nlayers={len(layers) - 1}\nname=60,{NAME_Y - 36},{W - 60},{NAME_Y + 36}\n"
    text += f"fill=0,{top},{fill.shape[1]},{top + fill.shape[0]}\n"
    players.write_files(out, pictures, text)
    return scene


def build(root, frames, upscale):
    build_fuse(root, frames, upscale)
    return {name.removeprefix("PROGRESO2_"): build_mission(root, name, frames, upscale) for name in MISSIONS}
