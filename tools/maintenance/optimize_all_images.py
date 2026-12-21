import os

from PIL import Image


def optimize_image(input_path, output_path, quality=80, max_width=600):
    try:
        if not os.path.exists(input_path):
            print(f"Error: {input_path} not found.")
            return False

        print(f"Optimizing {input_path}...")
        img = Image.open(input_path)
        
        # Convert to RGB if necessary (for PNG with transparency)
        if img.mode in ('RGBA', 'P'):
            # Create a white background
            background = Image.new('RGB', img.size, (255, 255, 255))
            if img.mode == 'P':
                img = img.convert('RGBA')
            background.paste(img, mask=img.split()[3] if len(img.split()) > 3 else None)
            img = background
        elif img.mode != 'RGB':
            img = img.convert('RGB')
        
        # Resize if too large
        if img.width > max_width:
            ratio = max_width / img.width
            new_height = int(img.height * ratio)
            img = img.resize((max_width, new_height), Image.Resampling.LANCZOS)
            print(f"Resized to {max_width}px width.")

        img.save(output_path, 'WEBP', quality=quality)
        
        orig_size = os.path.getsize(input_path) / 1024
        new_size = os.path.getsize(output_path) / 1024
        
        print(f"Success! {os.path.basename(input_path)} ({orig_size:.1f} KB) -> {os.path.basename(output_path)} ({new_size:.1f} KB)")
        return True
        
    except Exception as e:
        print(f"Failed to optimize {input_path}: {e}")
        return False

if __name__ == "__main__":
    base_dir = r"c:\Users\Little Human\Desktop\Ujuzi.Space\static\images"
    
    images_to_optimize = [
        ("logo.png", "logo.webp", 85, 200),
        ("ad_placeholder.png", "ad_placeholder.webp", 75, 400),
        ("lsk-logo.png", "lsk-logo.webp", 85, 150),
        ("mpesa-logo.png", "mpesa-logo.webp", 85, 150),
    ]
    
    for input_name, output_name, quality, max_width in images_to_optimize:
        input_file = os.path.join(base_dir, input_name)
        output_file = os.path.join(base_dir, output_name)
        optimize_image(input_file, output_file, quality, max_width)
    
    print("\nDone!")
