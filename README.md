# ImageMagic

ImageMagic is an offline Windows photo editor (the project folder and code are still named `BgReplacer`). You pick a main JPEG and an output folder, then click the action button. The subject is cut out once, and an editor opens with a live preview.

- **New background is optional.** Pick one and the button reads **Replace background**. Leave it empty, or remove it with ✕ on its card, and the button reads **Edit photo**: the photo keeps its own background, and every tool still works on it, for example a portrait-mode blur. For this the app builds a "clean plate", a copy of the background with the subject filled in from its surroundings, so blurring leaves no halo of the person's colours.
- **Output folder:** once you choose a folder, it stays the default for every photo until you close the app. Until then, it follows each photo's own folder.
- **One cut-out, tuned for hair.** Every photo gets the same three-step cut-out: a general model finds the subject, a matting model then looks only at the subject's bounding box and adds soft hair edges, and a colour step opens the gaps between hair strands so the new background shows through them. There is no quality switch to choose.

**The editor opens with a good start**, so the first view already looks good without touching anything. With a new background, **Natural look** is switched on and the person's light and colour get a gentle automatic fix. With the photo's own background, the same gentle fix goes on the whole photo. The fix only changes photos that are clearly too dark, too bright, flat or grey; a well-lit photo is left alone. Everything goes onto the normal sliders, a line on the Adjust tab says what was done, and **Reset all** goes back to zero.

Editor tools. Each tab shows the one or two controls most people need first; the rest are under **More options**, which is closed until you click it. All names use plain words:

- **Adjust** starts with **Quick fixes**, two buttons that set good values in one click. You can change them after.
  - **Natural look** sets Soft edges, a little Edge light and Match the light, so the person looks like they belong in the picture.
  - **Portrait blur** blurs the background like a camera with a big lens. When you keep the photo's own background it uses Blur by distance, with the person sharp; otherwise it uses Blur the background.
- **Adjust** also has **Turn the whole photo** left or right in 90° steps, **Tilt the person** ±45°, set **Person size** (10–400%, or scroll the mouse wheel), and drag the person to move them. **Center** puts the person in the middle, and **Reset all** undoes every change.
- **Brush:** paint on the photo. The preview shows the photo with the parts that are not part of the person dimmed and tinted red. Choose what the brush does, set **Brush size**, and paint. The brush has a soft edge.
  - **Erase from person** takes a part away from the person (for example a piece of the old background), and **Restore to person** brings a part back (for example an ear that was missed). Restored parts use the photo's own colours.
  - **Remove object** takes away something you don't want, such as a bin or a stranger. The stroke shows in blue while you paint; when you let go, the area is filled in with matching scenery by the LaMa model (about 2 to 4 seconds on this laptop). It changes the photo itself, so it works with the photo's own background and on the person too. It is greyed out if the model file is missing.
  - **Undo** (or Ctrl+Z) removes the last stroke and **Clear all** removes every stroke. Undoing a removal is instant. To fix small parts like hair, scroll on the photo to zoom in (up to 8×, around the mouse), and drag with the right mouse button to move around; **Show whole photo** zooms back out. Zoom works only on this tab.
  - Strokes stay on the right part of the photo when you turn or trim it, and every other tool, the saved picture and the PNG use them. Save repeats each removal on the full-size photo.
- **Colours:** **Background** chooses what is behind the person: **Photo** (or **New image**, if you picked one), a plain **Colour**, or a **Colour fade** from one colour at the top to another at the bottom. Click a colour button to pick its colour. Saving with a colour or a fade uses the `_bg-replaced` name. **Change the colours of** **Person** or **Background** sets brightness, contrast and saturation (−100 to +100) for each one.
- **Edges:** how the person sits on the background.
  - Shown first: **Soft edges** makes the outline softer, and **Shadow** adds a soft shadow of the person on the background behind them. The shadow suits a person near a wall or backdrop; it is not a ground shadow under the feet.
  - More options: **Outline size** (left makes the outline smaller and removes leftover old background, right makes it bigger and brings back lost hair), **Edge light** (a little light from the background falls on the person's edges), **Shadow side** and **Shadow softness**.
- **Blur:** a camera-style blur of the background; the person stays sharp.
  - Shown first: **Blur the background** sets the overall strength. **Blur by distance** uses a depth model (Depth Anything V2 Small) to measure distance in the photo, so far things get more blur, like a real camera. It works only when you keep the photo's own background.
  - More options: **What stays sharp** (for Blur by distance: left keeps near things sharp, right keeps far things sharp; it starts at the person and shows **Person** until you move it), **Blur towards top or bottom** with its **Sharp line** (0 = top of the picture, 100 = bottom), **Shape of blurred lights** (round or hexagon) and **Glow of bright lights**.
- **Style:** finishing for the whole picture, so person and background look like one photo.
  - Shown first: **Match the light** makes the person's brightness and colour closer to the background's, and **Colour style** applies Warm, Cool, Golden, Film or B&W.
  - More options: **Darker corners** and **Film texture**.
- **Crop:** choose **Final picture** to crop it freely or to a **Picture shape** (Original, 1:1, 4:5, 3:2 or 16:9). Choose **Original photo** to trim the photo first, for example to remove an object at the edge; the final picture follows this trim.
- **Hold to see the original photo:** press and hold to compare.
- **Save the person only (no background)** writes a PNG of the person, with your turn, tilt, size, position, edges, colours, style and crop, on a see-through background, as `<main-name>_cutout.png`. The editor stays open. It never overwrites a file.
- **Save** makes the full-size picture and writes it. **Discard** writes nothing. Clicking the action button again with the same photos reopens the editor at once, without finding the person again.
- **Start new:** appears after Save or Discard. It clears the photo, the background and all changes, so the app is as it was when it opened. Only the output folder is kept.

**Passport photo** (on the start screen) makes a passport or ID photo from the main photo:

- Choose **India 35×45 mm** (passport in India) or **2×2 inch** (Indian missions abroad, US passport and visa). Both allow a head of 25 to 35 mm, from the chin to the top of the head.
- The app cuts the person out, finds the face with a small face model (YuNet), and puts the head at the right size and height on a plain white background, with a gentle light fix. If it finds no face, it places the person by a guess and asks you to adjust.
- Guide lines on the preview show where the top of the head goes (red) and the range for the chin (blue). Drag to move the person, and scroll or use **Head size** to change the size. **Place it again** goes back to the automatic placement.
- **Save** writes `<main-name>_passport.jpg` at 300 dots per inch, so it prints at the right size. It never overwrites a file. The guide lines are not in the saved photo.
- Rules differ between offices and change over time; check the rules of the office you apply to before printing.

**Make a collage** (on the start screen) puts 2 to 9 photos together in one picture:

- **Photos:** use **Add photos**, or drop JPEGs on the preview. **Clear** removes them all.
- **Layout:** each number of photos has 3 or 4 layouts, such as equal grids or one big photo with smaller ones.
- **Free layout** (the last layout chip): each photo shows whole, in its own proportions, scattered with a slight tilt. On the preview, drag a photo to move it anywhere, scroll to resize it, and hold Ctrl (or Shift) while scrolling to rotate it. Clicking a photo brings it to the front. **Reset positions** scatters them again. Gap between photos doesn't apply; the border and a top or bottom title still keep photos clear of the edges. Free stays selected when you add photos.
- **On the preview:** drag a photo to choose which part shows in its cell, and scroll to zoom in (up to 4×). Drag a photo onto another cell to swap the two.
- **Picture shape:** 1:1, 4:5, 3:2 or 16:9. **Gap between photos**, **Border** and **Round corners** are sliders. **Background** offers preset colours, or **Custom…** to pick any colour.
- **Title:** optional text in a band at the **Top** or **Bottom**, or **Over photos** with a soft shadow. **Auto** title colour picks dark or white text to suit the background, or choose Black, White or Gold under More options.
- **Each photo** gets its own row with a frame shape picker and an optional caption. A photo's shape and caption move with it when you swap cells.
  - **Frame shape:** Rectangle (it follows **Round corners**), Circle, Heart, Hexagon or Star. A shaped photo sits in a centred square in its cell, with the background colour around it; drag and scroll still choose which part shows.
  - **Caption:** on a rectangle it's white on a soft dark fade at the bottom of the photo. On other shapes it goes under the shape, in dark or white to suit the background.
- Under **More options**: **Title colour**, **Letter style** and **Text size** (these apply to the title and captions. The six fonts come with Windows (Segoe UI, Arial Black, Georgia, Palatino, Segoe Print and Segoe Script), so nothing extra is bundled. If one is missing, the app uses Segoe UI or Arial instead. Text that is too long shrinks to fit), **Colour style**, **Darker corners** and **Film texture** (as in the photo editor, over the whole collage), and **Picture size**: Normal (3000 pixels on the long side) or Large for print (4000 pixels). The file is saved as `<first-cell-photo>_collage.jpg` at quality 95, and the usual `_1`, `_2`… rule means nothing is ever overwritten. No EXIF is copied, because the picture is made from several photos. The photos themselves are only read.

Nothing touches the disk until you press **Save**.

- **Nothing leaves the computer.** The model ships inside the app folder. The app has no network code and sends no telemetry, and a test fails if anything opens a socket during a run.
- **The main image is never changed.** Inputs are opened read-only. The app never writes to the main image's path, and it never overwrites any file.
- The result is saved as `<main-name>_bg-replaced.jpg`, or `<main-name>_edited.jpg` when the original background was kept, at quality 95 with the main image's EXIF data. If that name is taken it uses `_1`, `_2`, and so on.

## How it works

1. Both images are loaded with their EXIF orientation applied and converted to RGB.
2. A salient-object model finds the subject at its native 1024×1024 input size. The model is BiRefNet, with ISNet as the fallback.
3. The BiRefNet matting model runs on the subject's bounding box only, so its 1024-pixel input is spent on the subject instead of the whole frame. Its soft alpha is used in a band around the outline, and only where it agrees with the general model about what the subject is. Without the matting model file, this step is skipped.
4. The mask is scaled up to full resolution and its edges are refined with a guided filter.
5. Hair gaps are opened. Near the outline, each pixel is compared with the local subject colour and the local background colour. Pixels that are plainly a mix leaning to the old background become transparent. The step only lowers alpha, needs the two colours to differ clearly, and leaves pixels that fit neither colour, such as skin beside dark hair.
6. Edge colours are cleaned automatically. Semi-transparent edge pixels, such as hair, still carry the old background's colour; blur-fusion foreground estimation (Forte & Pitié, 2021) recovers their true colour, so no old-background fringe shows against the new one.
7. A new background is cover-fitted to the main image: scaled until it covers the frame, then centre-cropped. Without one, the photo's own clean plate is used. It is made by OpenCV inpainting under the subject only, so every other pixel stays exactly as photographed. The optional lens blur runs here, in linear light with a disc or hexagon kernel and highlight weighting. Focus falloff blends four blur strengths row by row.
8. Your edits are applied: rotation, photo crop, edge shift and softness, subject tilt, size and position (one affine warp of the cut-out), colours, match lighting (statistics transfer in Lab colour space), shadow, light wrap, the result crop, then the look, vignette and grain. The preview uses a downscaled copy. Save runs the same code on the full-size images.
9. The two images are alpha-blended and the result is saved.

Code: [bgreplacer/pipeline.py](bgreplacer/pipeline.py) (processing), [bgreplacer/collage.py](bgreplacer/collage.py) (collage layouts and rendering) and [bgreplacer/app.py](bgreplacer/app.py) (UI).

## Setup (once)

These steps also set the app up on another PC after cloning the repository. The repository holds only the source code. The Python environment, the models (about 2.3 GB) and the portable build are too large for GitHub and are recreated by the steps below.

Requires Git and Python 3.11+ (tested with 3.13).

On a new PC, get the code first:

```bash
git clone https://github.com/anandmohan-root/ImageMagic.git
```

```bash
cd ImageMagic
```

Then create the Python environment and install the libraries:

```bash
py -m venv .venv
```

```bash
.venv\Scripts\python -m pip install -r requirements-dev.txt
```

Download the models. This is the only step that uses the network, about 2.3 GB:

```bash
.venv\Scripts\python scripts\fetch_models.py
```

This puts six models in `models\` and writes their checksums to `models\SHA256SUMS.txt`: `BiRefNet-general-epoch_244.onnx` (MIT), `isnet-general-use.onnx` (Apache-2.0), `BiRefNet-matting-epoch_100.onnx` (MIT repository; for fine hair edges) `depth-anything-v2-small.onnx` (Apache-2.0; optional, for Blur by distance) `lama_fp32.onnx` (Apache-2.0; optional, for Remove object) and `face_detection_yunet_2023mar.onnx` (MIT, 230 KB; optional, finds the face for Passport photo). Without the matting model the cut-out skips its fine-hair step, without the depth model Blur by distance is disabled, without the LaMa model Remove object is greyed out, and without the face model Passport photo places the person by a guess. See [models/MODEL_LICENSES.txt](models/MODEL_LICENSES.txt).

## Run

**Recommended: the portable app.** Double-click **ImageMagic** on the desktop, or `dist\ImageMagic\ImageMagic.cmd`. The folder holds everything the app needs: a Python runtime, only the libraries the app uses, the code and the models. It works offline, needs no install, and you can copy the whole folder (about 2.7 GB) to another Windows PC. Its only programs are `python.exe` and `pythonw.exe`, signed by the Python Software Foundation, so Smart App Control lets it run. Tested on 2026-11-09: no block events. Rebuild it after code changes:

```bash
.venv\Scripts\python scripts\make_portable.py
```

The script copies this PC's Python install and the app's runtime libraries from `.venv`: PySide6-Essentials, onnxruntime, OpenCV, NumPy and Pillow, plus their dependencies. It downloads nothing. A `python313._pth` file isolates the bundled Python from `PYTHONPATH` and from other Python installs.

**From the project folder:** after Setup, run:

```bash
.venv\Scripts\pythonw main.py
```

**Smart App Control:** this laptop has Windows Smart App Control turned on. It decides about every unsigned or self-signed program with a cloud check, and the result changes over time:

| Date | Unsigned `BgReplacer.exe` | Self-signed `BgReplacer.exe` |
|---|---|---|
| 2026-11-08 | blocked | allowed |
| 2026-11-09 | blocked | **blocked** |

On 2026-11-09 Smart App Control also blocked pip's `pyinstaller.exe`. Microsoft documents that only certificates from its Trusted Root Program are accepted, so the self-signed `.exe` can't be relied on here.

The shortcut always works, because it starts the app with `pythonw.exe`, which is signed by the Python Software Foundation. The packaged `.exe` runs on PCs without Smart App Control, or when it's signed with a certificate from a trusted CA.

The first click loads the model, which takes a few seconds. After that the model stays loaded. On CPU, BiRefNet takes roughly 15–25 s per 12–24 MP photo. The app needs up to about 3.5 GB of RAM for a 12 MP photo and about 6 GB for a 24 MP photo, and drops back to about 1.6 GB between runs. If BiRefNet cannot load, the app falls back to ISNet.

**Optional GPU (DirectML):** run `pip uninstall onnxruntime`, then `pip install onnxruntime-directml`. The app uses DirectML automatically when it is available.

## Test

```bash
.venv\Scripts\python -m pytest
```

The tests cover cover-fit, alpha compositing, mask upscaling, EXIF orientation, output naming and no-overwrite, a full run that leaves the main image byte-identical, and offline behaviour:

- the socket guard trips if anything opens a socket;
- a full run with a tiny generated model opens no socket;
- a full run with the bundled real model opens no socket (skipped if the model has not been downloaded);
- the app package contains no network imports.

## Build (PyInstaller, folder build, signed)

```bash
powershell -ExecutionPolicy Bypass -File scripts\build_and_sign.ps1
```

This runs PyInstaller and then signs `BgReplacer.exe`:

- The first run creates a code-signing certificate, `CN=BgReplacer (local code signing)`, in your personal certificate store. It is valid for 5 years, and its private key cannot be exported. Later builds reuse it.
- The certificate is not added to any trusted store, so the .exe's Properties → Digital Signatures tab shows it as not trusted. That's expected. On this laptop, Smart App Control still blocks the self-signed `.exe` (see Run).
- Signing is offline: no timestamp server is contacted.

The unsigned equivalent is `.venv\Scripts\python -m PyInstaller --noconfirm BgReplacer.spec`. Use `python -m` because Smart App Control can block pip's `pyinstaller.exe` launcher.

The build goes to `dist\BgReplacer\`. Start `dist\BgReplacer\BgReplacer.exe`. The models are bundled inside `dist\BgReplacer\_internal\models\`, so you can copy the whole `dist\BgReplacer` folder to another Windows PC and run it with no Python and no internet.
