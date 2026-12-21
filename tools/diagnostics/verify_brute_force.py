
import io
import xml.etree.ElementTree as ET
import zipfile

import docx


# Simulate the brute force logic
def brute_force_extract(file_obj):
    file_obj.seek(0)
    try:
        with zipfile.ZipFile(file_obj) as z:
            xml_content = z.read('word/document.xml')
        tree = ET.fromstring(xml_content)
        ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
        texts = [node.text for node in tree.findall('.//w:t', ns) if node.text]
        return "".join(texts)
    except Exception as e:
        return f"Brute force error: {e}"

def test_extraction():
    # Create a real docx in memory
    doc = docx.Document()
    doc.add_paragraph("First paragraph.")
    doc.add_paragraph("Second paragraph with special characters & symbols.")
    
    f_out = io.BytesIO()
    doc.save(f_out)
    content = f_out.getvalue()
    
    # 1. Standard python-docx check
    f_in = io.BytesIO(content)
    test_doc = docx.Document(f_in)
    p_text = "\n".join([p.text for p in test_doc.paragraphs])
    print(f"python-docx result: {p_text}")
    
    # 2. Brute force check
    f_in.seek(0)
    b_text = brute_force_extract(f_in)
    print(f"Brute force result: {b_text}")
    
    if "First paragraph" in b_text and "Second paragraph" in b_text:
        print("SUCCESS: Brute force XML extraction works!")
    else:
        print("FAILURE: Brute force XML extraction missing content.")

if __name__ == "__main__":
    test_extraction()
