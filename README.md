# VS football blog

## Run it
    pip install -r requirements.txt
    python build.py
    python -m http.server 8000 --directory public
Open http://localhost:8000

## Before launch
1. Edit `config.json`: author and especially `base_url` (your real domain). Canonicals, sitemap and social tags depend on it.
2. Rewrite the About and Privacy pages and replace the two sample posts.

## New post
Add a file such as `content/posts/my-post.md`. The file name becomes the URL.

    ---
    title: Under 60 characters
    description: 70 to 160 characters summarising the post.
    category: Tactics
    date: 2026-12-17
    updated: 2026-12-20
    image: /images/photo.jpg
    image_alt: What the photo shows
    draft: false
    ---
    Your text in Markdown. Start subheadings with ##.

`updated`, `image`, `image_alt` and `draft` are optional. Put images in `static/images/`, ideally 1200x630, and only use photos you have rights to.

## Go live
Netlify, Cloudflare Pages or similar: build command `pip install -r requirements.txt && python build.py`, output folder `public`.
Then add the site to Google Search Console and submit `/sitemap.xml`.
