import fitz  # PyMuPDF
import os

def pdf_to_jpg(pdf_path, output_folder):
    # Open the PDF
    pdf_doc = fitz.open(pdf_path)

    # Create output folder if not exists
    if not os.path.exists(output_folder):
        os.makedirs(output_folder)

    for page_num in range(len(pdf_doc)):
        page = pdf_doc[page_num]
        # Render page to an image
        pix = page.get_pixmap(dpi=300)  # higher dpi = better quality
        output_path = os.path.join(output_folder, f"page_{page_num + 1}.jpg")
        pix.save(output_path)
        print(f"Saved {output_path}")

    pdf_doc.close()


if __name__ == "__main__":
    pdf_file = r"E:\Photos\Baby shower Dhruti&Akshay\Baby shower D&A.pdf"              # your PDF file
    output_dir = "output_images"        # folder for extracted JPGs
    pdf_to_jpg(pdf_file, output_dir)
