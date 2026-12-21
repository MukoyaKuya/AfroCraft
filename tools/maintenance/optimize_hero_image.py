import os

from PIL import Image


def optimize_image(input_path, output_path, quality=80):
    try:
        if not os.path.exists(input_path):
            print(f"Error: {input_path} not found.")
            return

        print(f"Optimizing {input_path}...")
        img = Image.open(input_path)
        
        # Resize if too large (e.g. width > 1920)
        if img.width > 2400:
            ratio = 2400 / img.width
            new_height = int(img.height * ratio)
            img = img.resize((2400, new_height), Image.Resampling.LANCZOS)
            print("Resized to 2400px width.")

        img.save(output_path, 'WEBP', quality=quality)
        
        orig_size = os.path.getsize(input_path) / 1024 / 1024
        new_size = os.path.getsize(output_path) / 1024 / 1024
        
        print(f"Success! {input_path} ({orig_size:.2f} MB) -> {output_path} ({new_size:.2f} MB)")
        
    except Exception as e:
        print(f"Failed to optimize: {e}")

if __name__ == "__main__":
    base_dir = r"c:\Users\Little Human\Desktop\Ujuzi.Space\static\images\images"
    input_file = os.path.join(base_dir, "3creators.png")
    output_file = os.path.join(base_dir, "3creators.webp")
    
    optimize_image(input_file, output_file)
