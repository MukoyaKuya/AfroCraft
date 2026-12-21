"""
Django Template Tag Split Fixer
================================
This script finds and fixes Django template tags that are split across multiple lines.
Django's template parser cannot handle tags where the opening/closing delimiters are on different lines.

Root cause of raw template tag rendering issue:
When tags like {{ variable }} or {% for %} are split across lines, Django outputs them as literal text.
"""

import re
from pathlib import Path


def fix_split_tags_in_file(filepath):
    """
    Fix split Django template tags in a single file.
    Returns: (was_modified, changes_made)
    """
    with open(filepath, encoding='utf-8') as f:
        content = f.read()
    
    original_content = content
    changes = []
    
    # Pattern 1: Fix split variable tags {{ ... }} across lines
    # Matches: {{ on one line, stuff, then }} on another line
    pattern1 = r'\{\{([^}]*?)\n\s*([^}]*?)\}\}'
    def replace1(match):
        changes.append("  - Fixed split {{ }} tag: merged content")
        return '{{' + match.group(1).strip() + ' ' + match.group(2).strip() + '}}'
    content = re.sub(pattern1, replace1, content)
    
    # Pattern 2: Fix split block tags {% ... %} across lines  
    # Matches: {% on one line, stuff, then %} on another line
    pattern2 = r'\{%([^%]*?)\n\s*([^%]*?)%\}'
    def replace2(match):
        changes.append("  - Fixed split {% %} tag: merged content")
        return '{%' + match.group(1).strip() + ' ' + match.group(2).strip() + '%}'
    content = re.sub(pattern2, replace2, content)
    
    # Pattern 3: Fix comment tags {# ... #} across lines
    pattern3 = r'\{#([^#]*?)\n\s*([^#]*?)#\}'
    def replace3(match):
        changes.append("  - Fixed split {# #} tag: merged content")
        return '{#' + match.group(1).strip() + ' ' + match.group(2).strip() + '#}'
    content = re.sub(pattern3, replace3, content)
    
    was_modified = content != original_content
    
    if was_modified:
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
    
    return was_modified, changes


def fix_templates_in_directory(template_dir):
    """
    Recursively fix all .html template files in a directory.
    """
    template_dir = Path(template_dir)
    
    if not template_dir.exists():
        print(f"[ERROR] Template directory not found: {template_dir}")
        return
    
    html_files = list(template_dir.rglob('*.html'))
    
    if not html_files:
        print(f"[WARNING] No .html files found in {template_dir}")
        return
    
    print(f"\n[SCANNING] {len(html_files)} template files for split tags...\n")
    
    total_fixed = 0
    files_modified = []
    
    for filepath in html_files:
        was_modified, changes = fix_split_tags_in_file(filepath)
        
        if was_modified:
            total_fixed += 1
            files_modified.append((filepath, changes))
            print(f"[FIXED] {filepath.relative_to(template_dir)}")
            for change in changes:
                print(change)
            print()
    
    print("\n" + "="*60)
    print("SUMMARY")
    print("="*60)
    print(f"Files scanned: {len(html_files)}")
    print(f"Files modified: {total_fixed}")
    
    if total_fixed == 0:
        print("\nNo split tags found! All templates are clean.")
    else:
        print(f"\nFixed {total_fixed} template file(s)!")
        print("\nModified files:")
        for filepath, _ in files_modified:
            print(f"  - {filepath}")
    
    print("\nIMPORTANT: Restart your Django dev server for changes to take effect!")
    print("="*60)


if __name__ == "__main__":
    # Fix templates in the main templates directory
    template_dir = Path(__file__).parent / "templates"
    fix_templates_in_directory(template_dir)
