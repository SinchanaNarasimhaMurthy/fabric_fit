## Outfit design

- Choose Shirt & pants or Dress, or upload an isolated front-view outfit with dark closed outlines on white or transparent paper.
- Open Top, Belt and Bottom in the sidebar. Each has a color picker, material, opacity and texture scale. Uncheck Apply to leave that part unchanged. Set hem ruffles separately for the top and bottom.
- Choose Cotton, Silk, Net, Nylon, Polyester, Denim, Linen, Velvet, Leather, Wool, Satin or Plain. Net lets the sketch show through the mesh.
- Turn on Adjust waist and assign panels. Move the two belt handles to match the red guides to the seams. For no belt set both to the same position. Turn off Follow enclosed seams for straight horizontal cuts.
- For a sleeve, pocket or accessory, select its map numbers, choose the destination and click Assign panels. Select Uncolored for exposed skin or Automatic to undo an assignment. Changing the source or outline settings resets panel assignments.
- Download preview exports the styled PNG without the guides.

## How it works

Pillow seals small gaps and flood-fills the background. NumPy groups connected enclosed areas and estimates the belt from pairs of dark seams near the waist. If no strong pair is found it starts at 42-46% of the garment height. The app groups panels by position and applies textures and shading independently to each group.

The grouping is geometric. Figures, overlapping garments or open seams may require manual correction. Connected areas with no dividing lines can only be split by horizontal boundaries. The ruffle effect shades fabric without changing its outline. Uploads are limited to 20 megapixels and scaled down for preview and export.

## Pictures and drawing

In Fabric photos, add PNG or JPEG pictures. Keep them in the uploader to reuse during this session. Choose a picture in the Top, Belt or Bottom settings. Repeat pattern tiles it at the texture size. Turn it off for a centered crop. Plain keeps the picture colors at full opacity with ruffles off.

Use Pencil on the After preview to add marks. Pick an ink color and stroke size. Erase fabric reveals the original sketch under the brush. Restore fabric reverses that locally. Erase pencil only removes ink. Undo, Redo and Clear marks affect the drawing layer. Drawing history is stored per sketch in browser tab session storage when available. Download preview saves a flattened PNG including the drawing. Download before closing the tab.

## Layered outfits and camera

Choose a sample or upload a sketch and select Jacket & tie, Waistcoat & tie, Sweater or Long coat. For full figures, enable the head and shoes option and adjust the range to span shoulders through trouser hems. Use the panel map to correct predictions or choose Manual only for freehand work.

In Fabric photos, enable Use camera, grant camera access if desired, and take a close-up of cloth. Uploading a photo works too. Pick a material or uploaded picture under Pen fabric and select Fabric pen over the preview. Weave size changes the repeat scale, while Size changes stroke width. Erase marks removes painted strokes. Erase fabric removes the automatic styling below. Fabric pen strokes can cross garment boundaries. The current tab stores drawing history including reduced photo tiles in session storage.

layers.py generates 16 labeled front-view designs per layered outfit type and fits a five-nearest-neighbor classifier on demand. It compares panel centers, dimensions and areas. It has no real-world training set. The example tests use separate synthetic designs. Cropped figures, angled poses, open seams and background marks can reduce accuracy. Garment suggestions depend on the outfit type you choose.

## Local accounts

On the first visit choose Create account and enter a username and a password of at least 12 characters. Registration signs you in. Use Sign out in the sidebar to leave the studio. Refreshing the page may require signing in again. Download designs before leaving. Accounts do not save projects.

Registration is open to anyone who can reach this installation. Keep the prototype on localhost. The .fabricfit folder holds a SQLite database of usernames, salts and scrypt password hashes. Git ignores it, but folder sync or backups may include it. Use a unique password. There is no password recovery or email verification. The browser can retain drawing data in tab session storage until the tab closes.
