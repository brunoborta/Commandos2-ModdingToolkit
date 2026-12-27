"""HD screens of the text that opens a mission, over the picture of its loading screen."""

from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import players
import screens
from players import smooth

W, H = 1920, 1080
FONT = "palab.ttf"  # Palatino Linotype, part of Windows
SIZE, LINE, TRACK, INDENT = 38, 54, 1.0, 74
LEFT, RIGHT, TOP = 190, 1730, 112  # TOP is the first line's middle

# The game has these only as part of the pictures. File in DATA/BRIEFING -> picture, text.
TEXTS = {
    "BH_SBN": (
        "SB",
        """In May 1941, after having subdued the whole of Western Europe, the German army concentrates all its
efforts in the war on England, the last bastion against the expansion of the Third Reich. Having failed on
their invasion of the island nation due to the superior power of the British Navy, the Germans are now
concentrating on a war of attrition. England, isolated from the continent, depends on supplies, especially
weapons and fuel which arrive from the other side of the Atlantic. These supplies are growing ever more
scarce. The German submarine fleet, the "wolfpacks", hound on the allied convoys which suffer enormous
losses. La Pallice located on the French coast, near La Rochelle, is the most important German submarine
base. Constructed like a bunker, it is an impregnable fortress. Its piers built under tonnes of reinforced
concrete are invulnerable to aerial attacks. It is the perfect base from where to carry out the deadly
patrols. It is the U-boats' lair.""",
    ),
    "BH_HL": (
        "HL",
        """May 1941. The rise in the sinking of allied ships by the hand of the German submarines continue to
increase, reaching during the record sum of 700,000 tonnes.

The frigid waters of the North Sea are the most dangerous for the allied vessels. The area is under the
constant patrol of German destroyers and submarines, which also count on the aerial support of units
stationed in Norway, Denmark and Northern Germany. The Reich zealously protects these waters, the doorway
to their most important shipyards, ports and industrial installations in northern Germany. The British Navy
imposing its superiority in the Atlantic and other European seas at the cost of the loss of hundreds of
ships dares not venture into this deadly area. The enormous blocks of ice, and the minefields, as well as
the continuous patrols by the German U-boats and destroyers make this area the nightmare of British
seamen.""",
    ),
    "BH_BU": (
        "BU",
        """May 1942. After conquering Hong Kong, Singapore, and the Philippines, Japan overcomes Thailand and
Burma in a few weeks. Its next objective: India.

The plan consists in launching a powerful offensive through the borders of Burma, advancing to Calcutta,
there joining its forces landed on the southern Indian coast, thus trapping the allies in a deadly pincer
move.

The Allied High Command settled on the plains of Imphal, knows the key to preserve India consists in
stopping the Japanese offensive at the border. This is a heroic task as the allied troops are outnumbered
and exhausted from months of defeats and withdrawals in the Asian continent.

Cut off and with no hope for reinforcements in weeks, the only hope lies on a single battalion of the
British Army, a group of mercenary fighters of Indian origins, fearful warriors known for their ferocity
and courage in battle.
The Ghurkas 1st Battalion.""",
    ),
    "BH_KW": (
        "KW",
        """June 1942. The Japanese expansion in the Pacific continues. The allied prisoners numbering their tens
of thousands are directed to prisoner camps where they are forced into slave labor in the most inhumane of
conditions. Many perish, victims of beatings, starvation and epidemics.

In Thailand, the prisoners from one of these camps are pressed in to the construction of the Tamarkan
bridge, which will complete the vital railway link to Burma, allowing for the movement of men and supplies
to the interior of the continent.

Its opening is readied for the 17th of June with a special train of the Japanese high command running the
whole railway line ending with the crossing of the Tamarkan bridge, the bridge over the River Kwai.""",
    ),
    "BH_IS": (
        "IS",
        """On the 28th of May the allies achieve a very important victory in Midway, breaking the Japanese advance
in the south Pacific as well as equalizing their naval forces with the destruction of four Japanese
aircraft carriers.

But in July of 1942 Allied Naval Intelligence sounds the alarm. The Japanese have constructed an airfield
on the larger of the Solomon Islands, Guadalcanal, from where they could continue their offensive.

The Allied High Command draws up a plan to take the island, code named operation "Watchtower", the largest
amphibious assault since the beginning of the conflict. But there is an important obstacle in their way,
the island of Savo, located north of Guadalcanal. Strongly fortified, the island is bristling with large
artillery, protected in underground tunnels, safe from the attack of bombers. In these conditions any
landing attempt at Guadalcanal would be a massacre. The island of Savo is the key to Guadalcanal.""",
    ),
    "BH_PT": (
        "PT",
        """Spring of 1944. Indochina remains a French colony but is actually under Japanese control.

The Japanese have established important garrisons in the area. Indochina is an extremely important base as
it supplies provisions to the Japanese Navy, who are in turn protected by a crushing aerial defense. They
have also built military port installations of which Haiphong is the most important.

The nearby town has also been converted to serve as a diversion for the Japanese sailors.""",
    ),
    "BH_RY": (
        "RY",
        """6th of June has come. With the landings at Normandy a third front is created and the European
liberation war is commenced. The beaches of Juno, Omaha, Sword, Utah and Gold are witness to the
disembarking of hundreds of thousands of men who form the first beach heads. The next key objective is the
taking of Cherbourg, which would allow the establishment of a permanent port to receive the necessary
supplies and reinforcements to fortify the allied positions and continue their advance on the continent.

But the troops of the Wehrmacht at the commands of Erwin Rommel initially disconcerted by the surprise are
re-organizing to launch a decisive counter-attack and push the allied troops back to the sea. During the
week of the 19th of June, violent storms hit the Channel which renders useless the ports of Mulberry
Harbors established at the beaches of Normandy. The taking of Cherbourg is vital for the receipt of
reinforcements and above all the armored units with which to confront the German panzer divisions. At the
bocages of Normandy the most desperate struggle of the Second World War is about to break loose.""",
    ),
    "BH_PA": (
        "PA",
        """August 1944. Three months after the landings of Normandy more than half of France is under allied
control. In the morning August 19 General Eisenhower sends the French 2nd Armored Division, with the
support of American troops, with the mission to liberate Paris. After four years of occupation the dream of
millions of Frenchmen is about to become reality.

But Hitler has different plans. His orders are clear "Paris must only fall into enemy hands as a heap of
rubble". General Dietrich Von Choltitz commander of the occupation troops of Paris is in charge of the
demolition of the city. From his headquarters in the Hotel Meurice he oversees the labor of the German
813th Engineer Corps that has planted tonnes of explosives in the city.""",
    ),
    "BH_CZ": (
        "CZ",
        """In a small town in eastern Germany, on the top of a hill, surrounded by the river Mulde, rises the
most impregnable fortress of the Third Reich, Colditz Castle. Now converted into a prison, housing as well
as some high ranking military personnel, those allied prisoners who have tried escaping from other camps.

Colditz is considered by the Germans as the "sonderlager", a maximum security prison. Colditz is the pride
of the German penitentiary system, reputedly "escape-proof". For the allied prisoners the only way to exit
Colditz is death.""",
    ),
}


def wrap(text, font):
    """The lines, each with its first column"""
    lines = []
    width = lambda s: font.getlength(s) + TRACK * len(s)
    for paragraph in text.split("\n\n"):
        # The one line that starts without the indent.
        parts = paragraph.split("\nThe Ghurkas")
        for i, part in enumerate(parts):
            x, line = (0, "The Ghurkas") if i else (INDENT, "")
            for word in part.split():
                longer = f"{line} {word}".strip()
                if line and x + width(longer) > RIGHT - LEFT:
                    lines.append((x, line))
                    x, longer = 0, word
                line = longer
            lines.append((x, line))
    return lines


def lettering(text):
    """Coverage of the whole text and the row where it ends"""
    ss = screens.SS
    font, large = (ImageFont.truetype(FONT, SIZE * k) for k in (1, ss))
    lines = wrap(text, font)
    sheet = Image.new("L", (W * ss, H * ss))
    draw = ImageDraw.Draw(sheet)
    for i, (x, line) in enumerate(lines):
        x = (LEFT + x) * ss
        for c in line:
            draw.text((x, (TOP + i * LINE + SIZE * 0.35) * ss), c, font=large, fill=255, anchor="ls")
            x += large.getlength(c) + TRACK * ss
    return np.asarray(sheet.resize((W, H), Image.BOX), np.float32) / 255, TOP + len(lines) * LINE


def draw(scene, text):
    """The scene worn into the paper of the menus, with the paper's emblem showing through"""
    screens.rng = np.random.default_rng(11)
    paper = screens.bg
    x, y = np.arange(W, dtype=np.float32)[None], np.arange(H, dtype=np.float32)[:, None]
    worn = screens.noise(H // 4, W // 4, 9)
    worn = cv2.resize(worn, (W, H), interpolation=cv2.INTER_CUBIC) * 22
    edge = np.minimum(np.minimum(x, W - 1 - x), np.minimum(y, H - 1 - y) * 1.1)
    k = (smooth((edge - 34 + worn) / 130) * 0.92)[..., None]
    # Mostly the emblem in the corner: the rest of the menus' paper has a knife.
    relief = paper - cv2.GaussianBlur(paper, (0, 0), 22)
    relief *= (0.12 + 0.8 * smooth((x - 1540) / 90) * smooth((y - 730) / 90))[..., None]
    img = paper * 0.72 * (1 - k) + (scene * 0.95 + relief) * k

    ink, end = lettering(text)
    # Darker behind the text, so that it reads over a bright sky.
    behind = smooth((end + 60 - y) / 200) * smooth((x - 40) / 200) * smooth((W - 40 - x) / 200)
    img *= (1 - 0.45 * behind)[..., None]
    outline = cv2.dilate(ink, np.ones((5, 5)))
    glow = np.clip(cv2.GaussianBlur(outline, (0, 0), 5) * 1.2, 0, 1)
    dark = np.clip(np.roll(cv2.GaussianBlur(outline, (0, 0), 1.2), (1, 1), (0, 1)), 0, 1)
    for m, colour, amount in ((glow, (8, 12, 14), 0.6), (dark, (8, 12, 14), 0.85), (ink, (222, 236, 240), 1)):
        screens.over(img, m, 0, 0, colour, amount)
    return screens.finish(img)


def build(root, scenes):
    """`scenes` are the pictures of loading.py. Uses the paper in `screens`."""
    for file, (scene, text) in TEXTS.items():
        out = Path(root, f"history-{file.removeprefix('BH_').lower()}")
        out.mkdir()
        head = players.layout((W, H), []).replace("\n\n[text]", "\nanywhere=1\n\n[text]")
        players.write_files(out, [draw(scenes[scene], text)], head)
