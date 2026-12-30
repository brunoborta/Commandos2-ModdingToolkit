"""HD screens of the text that opens a mission, beside the picture of its loading screen."""

import re
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import players
import screens
from players import smooth
from results import TITLE

W, H = 1920, 1080
LEFT, RIGHT = 930, 1810  # the text's column, over the dark side of the picture
INDENT, GAP = 50, 16  # of a paragraph
SIZES = (31, 44), (29, 38)  # of the letters and the lines: the first that fits
TITLE_CAP, TITLE_ROOM = 40, 104  # height of its letters, and from its middle to the text
TALLEST = 860

# The game has these only as part of the pictures. File in DATA/BRIEFING -> picture, title, text.
TEXTS = {
    "BH_SBN": (
        "SB",
        "NIGHT OF THE WOLVES",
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
        "WHITE DEATH",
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
        "TARGET BURMA",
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
        "BRIDGE OVER THE RIVER KWAI",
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
        "GUNS OF SAVO ISLAND",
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
        "THE GIANT IN HAIPHONG",
        """Spring of 1944. Indochina remains a French colony but is actually under Japanese control.

The Japanese have established important garrisons in the area. Indochina is an extremely important base as
it supplies provisions to the Japanese Navy, who are in turn protected by a crushing aerial defense. They
have also built military port installations of which Haiphong is the most important.

The nearby town has also been converted to serve as a diversion for the Japanese sailors.""",
    ),
    "BH_RY": (
        "RY",
        "SAVING PRIVATE SMITH",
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
        "IS PARIS BURNING?",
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
        "CASTLE OF COLDITZ",
        """In a small town in eastern Germany, on the top of a hill, surrounded by the river Mulde, rises the
most impregnable fortress of the Third Reich, Colditz Castle. Now converted into a prison, housing as well
as some high ranking military personnel, those allied prisoners who have tried escaping from other camps.

Colditz is considered by the Germans as the "sonderlager", a maximum security prison. Colditz is the pride
of the German penitentiary system, reputedly "escape-proof". For the allied prisoners the only way to exit
Colditz is death.""",
    ),
}


def curly(text):
    text = re.sub(r'(^|\s)"\s*', "\\1\u201c", text)
    return text.replace('"', "\u201d").replace("'", "\u2019")


def wrap(text, font):
    """The lines: first column, text and paragraph"""
    lines = []
    for i, paragraph in enumerate(curly(text).split("\n\n")):
        # The one line that starts without the indent.
        for part in paragraph.replace("\nThe Ghurkas", "\n\nThe Ghurkas").split("\n\n"):
            x, line = (0 if part.startswith("The Ghurkas") else INDENT), ""
            for word in part.split():
                longer = f"{line} {word}".strip()
                if line and x + font.getlength(longer) > RIGHT - LEFT:
                    lines.append((x, line, i))
                    x, longer = 0, word
                line = longer
            lines.append((x, line, i))
    return lines


def lettering(text):
    """Coverage of the whole text and the middle row of its title, both in the middle of the screen"""
    ss = screens.SS
    for size, row in SIZES:
        lines = wrap(text, ImageFont.truetype(screens.FONT, size, layout_engine=ImageFont.Layout.BASIC))
        height = len(lines) * row + lines[-1][2] * GAP
        if TITLE_ROOM + height <= TALLEST:
            break
    top = (H - height + TITLE_ROOM) // 2
    font = ImageFont.truetype(screens.FONT, size * ss, layout_engine=ImageFont.Layout.BASIC)
    sheet = Image.new("L", (W * ss, H * ss))
    draw = ImageDraw.Draw(sheet)
    for i, (x, line, paragraph) in enumerate(lines):
        y = top + (i + 0.5) * row + paragraph * GAP + size * 0.3
        draw.text(((LEFT + x) * ss, y * ss), line, font=font, fill=255, anchor="ls")
    return np.asarray(sheet.resize((W, H), Image.BOX), np.float32) / 255, top - TITLE_ROOM + TITLE_CAP // 2


def draw(scene, title, text):
    """The scene, which goes dark towards the side of the text"""
    screens.rng = np.random.default_rng(11)
    x = np.arange(W, dtype=np.float32)[None, :, None]
    img = scene * (1 - 0.86 * smooth((x - 520) / 560)) * np.float32((0.9, 0.97, 1))
    ink, y = lettering(text)
    cap = TITLE_CAP
    while screens.textw(title, cap, 4)[2] > RIGHT - LEFT:
        cap -= 1
    screens.write(img, title, (LEFT + RIGHT) // 2, y, cap, 4, TITLE)
    dark = np.roll(cv2.GaussianBlur(cv2.dilate(ink, np.ones((3, 3))), (0, 0), 1.4), (2, 2), (0, 1))
    screens.over(img, np.clip(dark, 0, 1), 0, 0, (5, 7, 8), 0.85)
    screens.over(img, ink, 0, 0, screens.CREAM[::-1], 1)
    return screens.finish(img)


def build(root, scenes):
    """`scenes` are the pictures of loading.py."""
    for file, (scene, title, text) in TEXTS.items():
        out = Path(root, f"history-{file.removeprefix('BH_').lower()}")
        out.mkdir()
        head = players.layout((W, H), []).replace("\n\n[text]", "\nanywhere=1\n\n[text]")
        players.write_files(out, [draw(scenes[scene], title, text)], head)
