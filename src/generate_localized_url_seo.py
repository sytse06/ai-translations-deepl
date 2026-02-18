#!/usr/bin/env python3
"""
Generate CSV file with page metadata for SEO translation.
Populate PAGES_DATA and ADDITIONAL_PAGES with your own site's URLs,
page titles, meta descriptions, and image references.
This data includes: URL, Page Title, Meta Description, and all Images with Alt Text
"""

import csv
import os

# Replace these example entries with your own site's pages
PAGES_DATA = [
    {
        "url": "https://your-site.com/nl",
        "title": "Your Site - Home",
        "meta_desc": "Your site description here.",
        "images": [
            ("https://your-site.com/visuals/logo.svg", "Site logo"),
            ("https://your-site.com/images/hero.jpg", "Hero image"),
        ]
    },
    {
        "url": "https://your-site.com/nl/products",
        "title": "Products - Your Site",
        "meta_desc": "Browse our product range.",
        "images": [
            ("https://your-site.com/images/product-hero.jpg", "Product overview"),
        ]
    },
    {
        "url": "https://your-site.com/nl/about",
        "title": "About - Your Site",
        "meta_desc": "Learn more about us.",
        "images": []
    },
]

# Add additional pages here
ADDITIONAL_PAGES = [
    {"url": "https://your-site.com/nl/contact", "title": "Contact", "meta_desc": "Get in touch.", "images": []},
]

# Combine all pages
ALL_PAGES = PAGES_DATA + ADDITIONAL_PAGES


def generate_csv(output_file='seo_metadata.csv'):
    """Generate CSV file with all page metadata"""

    with open(output_file, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)

        # Write header
        writer.writerow(['URL', 'Page Title', 'Meta Description', 'Image URL', 'Image Alt Text'])

        # Write data for each page
        for page in ALL_PAGES:
            url = page['url']
            title = page['title']
            meta_desc = page['meta_desc']
            images = page.get('images', [])

            if images:
                for img_url, img_alt in images:
                    writer.writerow([url, title, meta_desc, img_url, img_alt])
            else:
                # Page has no images, still write a row
                writer.writerow([url, title, meta_desc, '', ''])

    print(f"✅ CSV file generated: {output_file}")
    print(f"📊 Total pages: {len(ALL_PAGES)}")

    # Count total images
    total_images = sum(len(page.get('images', [])) for page in ALL_PAGES)
    print(f"🖼️  Total images: {total_images}")


if __name__ == '__main__':
    # Generate the CSV file
    output_path = os.path.join(os.path.dirname(__file__), 'seo_metadata.csv')
    generate_csv(output_path)
