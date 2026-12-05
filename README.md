# 🚂🎢 TycoonCraft

**TycoonCraft** is a nostalgic, **16x16** isometric-inspired resource pack for **Minecraft 26.3** that blends the iconic pixel-art aesthetics of classic late-90s/early-2000s simulation games: **OpenTTD** (Transport Tycoon Deluxe) and **RollerCoaster Tycoon (1 & 2)**.

Staying faithful to Minecraft's native **16x16** grid, this pack transforms your blocky worlds into a bustling, vibrant miniature diorama filled with crisp pixel dithering, bold industrial rails, and theme-park charm—with zero performance loss!

---

## 💻 How It's Made (From Pure C to Python!)

Unlike traditional resource packs drawn by hand in image editors, **TycoonCraft is generated 100% programmatically**—with zero AI-generated art and zero external GUI drawing software!

* **Originally Written in C:** The project started as a low-level **pure C** program, drawing raw pixel buffers into `16x16` `.png` files and writing pack metadata (`.mcmeta`) using the exact same code-driven asset approach as my block game **[Game666](https://github.com/MelvinMod/Game666)**.
* **Converted to Python for Everyone:** After getting the C generator working, I converted the codebase to **Python** so that anyone can easily read, tweak, modify palettes, or generate their own custom textures without needing to compile C code!

---

## ✨ Features

### 🚆 OpenTTD-Inspired Elements
* **Industrial Logistics:** Redesigned 16x16 rails, powered rails, activator rails, and minecarts modeled after classic diesel, electric, and steam locomotives.
* **Classic Terrain & Grids:** Crisp grass, dirt, and stone textures utilizing retro 256-color-style dithering palettes reminiscent of temperate, sub-arctic, and tropical climates.
* **Town & Factory Blocks:** Bricks, concrete, terracotta, and iron blocks styled after classic TTD town buildings, steel mills, and coal mines.

### 🎡 RollerCoaster Tycoon-Inspired Elements
* **Theme Park Aesthetics:** Vibrant, high-contrast colors for wool, glazed terracotta, and concrete to build colorful stalls, kiosks, and carnival rides.
* **Park Paths & Scenery:** Cobblestone, stone bricks, and wooden planks reimagined as classic RCT queue lines, tarmac paths, and wooden boardwalks.
* **Retro UI & HUD:** Custom inventory screens, hotbar, buttons, and menu backgrounds styled after Chris Sawyer’s classic windowed management interfaces (complete with chunky pixel bevels and title bars!).

---

## 📸 Screenshots

<img width="1920" height="1014" alt="image" src="https://github.com/user-attachments/assets/35f2ba38-20b0-403a-9941-44d51ad746e5" />
<img width="1920" height="1014" alt="image" src="https://github.com/user-attachments/assets/551449ba-a248-4305-89ee-9f09661a1591" />
<img width="1920" height="1020" alt="444" src="https://github.com/user-attachments/assets/5bac5f29-d49a-4bd1-b8e7-acd90a62b970" />


---

## 📥 Installation

1. Download the latest `TycoonCraft.zip` from the [Releases](../../releases) page.
2. Open **Minecraft 26.3**.
3. Go to **Options** $\rightarrow$ **Resource Packs...**
4. Click **Open Pack Folder**.
5. Drag and drop the downloaded `.zip` file into the `resourcepacks` folder (do not unzip it).
6. Return to Minecraft, move **TycoonCraft** to the **Selected** column, and click **Done**.

---

## 🛠️ Generating Textures Yourself (Python)

Because the C generator was ported to **Python**, building or customizing the pack takes just seconds:

```bash
# Install Pillow if needed for PNG generation
pip install pillow

# Run the generator script to output the resource pack
python (the generator in ".py" file)
```
*(Update `generate_pack.py` above to match your exact Python script filename)*

---

## ⚙️ Recommended Settings & Mods

While **TycoonCraft** runs smoothly out of the box in Vanilla Minecraft 26.3, the following tweaks enhance the classic isometric tycoon vibe:
* **Smooth Lighting:** Set to `Minimum` or `Off` for sharper, classic tile-by-tile shading.
* **FOV:** Set to `30`–`50` (or use an isometric camera mod) to mimic the classic 2.5D dimetric projection.
* **Shaders:** Use lightweight shaders with crisp shadows and zero bloom/motion blur to keep the 16x16 pixel art sharp.

---

## 🗺️ Roadmap

- [x] Core 16x16 terrain, foliage, and water palettes (originally built in C, ported to Python)
- [x] Rails, minecarts, and redstone components
- [x] Retro windowed GUI & HUD overhaul
- [ ] Custom villager professions (Mechanics, Handymen, Security Guards, Entertainers)
- [ ] Procedurally synthesized retro sound effects in Python (cash register *cha-ching*, train whistles, coaster clacks)
- [ ] Connected Textures (CTM) support for seamless park paths and factory roofs

---

## 🤝 Contributing & Feedback

Found a bug, missing texture, or have an idea for a classic tycoon reference?
* Open an [Issue](../../issues) on GitHub.
* Submit a Pull Request if you'd like to contribute Python texture-generation code or palettes.

---

## 📜 Credits & Copyright

* **Created by:** [MelvinMod]([https://github.com](https://github.com/MelvinMod))
* **Inspired by:** *Transport Tycoon Deluxe / OpenTTD* and *RollerCoaster Tycoon* by Chris Sawyer.
* **Copyright & Remixing:** You are completely welcome to use, remix, edit, and create your own texture packs in this same style! See [COPYRIGHT.md](COPYRIGHT.md) for full details.

---

<p align="center">
  <i>"Guest 412 thinks TycoonCraft is really good value!"</i>
</p>
