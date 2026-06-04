from docx import Document

path = r"C:\Users\Sowmiya\Documents\mindspace\services\llm\faq.docx"  # make sure faq.docx is in services/llm/
doc  = Document(path)

print(f"Total paragraphs: {len(doc.paragraphs)}")
print("\n--- Raw content ---")
for i, para in enumerate(doc.paragraphs[:30]):
    print(f"[{i}] repr: {repr(para.text)}")