
path = r'c:\Users\Little Human\Desktop\Ujuzi.Space\templates\skillhub\feed.html'
with open(path, encoding='utf-8') as f:
    content = f.read()

# Fix the known bad line
bad_patterns = [
    "let hasMore = {{ has_more| yesno: 'true,false' }};",
    "let page = {{ next_page|default: 2",
]

replacements = {
    "let hasMore = {{ has_more| yesno: 'true,false' }};": "let hasMore = {{ has_more|yesno:'true,false' }};",
    "let page = {{ next_page|default: 2": "let page = {{ next_page|default:2",
}

new_content = content
for bad, good in replacements.items():
    if bad in new_content:
        new_content = new_content.replace(bad, good)
        print(f"Fixed: {bad}")

# Also check for the weird multiline split of next_page
if "let page = {{ next_page|default:2\n    }};" in new_content:
   new_content = new_content.replace("let page = {{ next_page|default:2\n    }};", "let page = {{ next_page|default:2 }};")
   print("Fixed multiline next_page")

# Also fix the original multiline split if above verify failed to catch exact string
if "let page = {{ next_page|default: 2\n    }};" in new_content:
   new_content = new_content.replace("let page = {{ next_page|default: 2\n    }};", "let page = {{ next_page|default:2 }};")
   print("Fixed multiline next_page variant 2")

with open(path, 'w', encoding='utf-8') as f:
    f.write(new_content)
