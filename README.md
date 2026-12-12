# Allawah Community Church — website

Live preview: https://allawah-church.github.io/Allawah-Church-Trial/

## Editing the website (church staff)

1. Go to **https://app.pagescms.org** and sign in with GitHub.
2. Open **Allawah-Church-Trial**.
3. Use the menu on the left:
   - **Site settings** – church name, address, email, social links, top menu, footer, school terms.
   - **Pages** – Home, About Us, Our Gatherings, Christmas, Connect with us. Each page is a list of sections you can edit, reorder, hide or delete.
   - **Events** – add as many as you like. They can repeat weekly, fortnightly, or monthly on a set week (e.g. 1st Sunday). Past events disappear on their own.
   - **New pages** – start a new Event page (like Christmas), Story page (like About Us) or Sections page (like Our Gatherings).
4. Click **Save**. The website updates in about a minute.

### Hiding a page
Open the page and switch off **Show on website**, or set **Switch off from** to a date after today. The page and every link to it disappear. Switch it back on to bring it back.

A switch-off date (or an event's **Stop repeating after** date) that is the same day it was saved is ignored, so a page can't be switched off by accident. To switch something off straight away, use **Show on website**.

### Text formatting
| Type this | To get |
|---|---|
| `*word*` | yellow word |
| `_word_` | orange word |
| `~word~` | script (handwriting) font |
| `**word**` | bold |
| `__word__` | italic |
| `[Text](about.html)` | a link |
| `^` | the yellow roof from the logo |
| a new line | a line break (a blank line starts a new paragraph) |

### Link shortcuts
`{directions}` Google Maps directions · `{watch}` YouTube · `{email}` church email

### Photos
Upload in any photo field. Landscape photos at least 1600px wide work best for big photos; JPG under 1MB keeps the site fast. Use **Photo focus point** (e.g. `50% 30%`) if heads get cropped.

## How it works (for whoever looks after the site)

- Content lives in `content/` as JSON files. Pages CMS edits these (forms are defined in `.pages.yml`).
- `_build/build.py` turns the content into the `.html` pages, `events.json` and calendar files. Layout, fonts and colours are fixed in the build script and `styles.css`.
- `.github/workflows/build.yml` runs the build on every save, once a day (so dated items hide themselves), and from the Actions tab (**Run workflow**).
- To build locally: `python3 _build/build.py` (Python 3, no extra packages).
- Upcoming event dates are worked out in the visitor's browser by `site.js`, so repeating events always show their next date.
