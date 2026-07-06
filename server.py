import os
import tempfile
import zipfile
import io
import re
from flask import Flask, request, jsonify, send_file, send_from_directory
from PIL import Image
import fitz  # PyMuPDF
from pdf2docx import Converter
import docx2pdf

app = Flask(__name__, static_folder='.', static_url_path='')

# Utility to parse page range (1-indexed for user input, returns sorted list of pages)
def parse_custom_range(range_str, max_pages):
    pages = set()
    if not range_str or not range_str.strip():
        return list(range(1, max_pages + 1))
    
    parts = range_str.split(',')
    for part in parts:
        part = part.strip()
        if '-' in part:
            try:
                start_str, end_str = part.split('-')
                start = int(start_str.strip())
                end = int(end_str.strip())
                min_p = max(1, min(start, end))
                max_p = min(max_pages, max(start, end))
                for i in range(min_p, max_p + 1):
                    pages.add(i)
            except ValueError:
                pass
        else:
            try:
                pageNum = int(part)
                if 1 <= pageNum <= max_pages:
                    pages.add(pageNum)
            except ValueError:
                pass
    return sorted(list(pages))

@app.route('/')
def index():
    return send_from_directory('.', 'index.html')

@app.route('/api/browse_folder', methods=['POST'])
def browse_folder():
    try:
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.lift()
        root.attributes('-topmost', True)
        folder = filedialog.askdirectory(title="Select Output Folder")
        root.destroy()
        return jsonify({"folder": folder})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/log', methods=['POST'])
def client_log():
    data = request.json
    log_type = data.get('type', 'log')
    message = data.get('message', '')
    print(f"[BROWSER {log_type.upper()}] {message}")
    return jsonify({"status": "ok"})

@app.route('/api/open_folder', methods=['POST'])
def open_folder():
    data = request.json or {}
    path = data.get('path')
    if not path or not os.path.exists(path):
        return jsonify({"error": "Folder path is invalid or does not exist"}), 400
    try:
        os.startfile(path)
        return jsonify({"status": "success"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/detect', methods=['POST'])
def detect_operations():
    # Detect operations based on the extensions of files in the batch
    data = request.json or {}
    extensions = [ext.lower().replace('.', '') for ext in data.get('extensions', [])]
    
    if not extensions:
        return jsonify({"operations": [], "category": "none"})
        
    # All files are PDFs
    if all(ext == 'pdf' for ext in extensions):
        ops = [
            {"id": "pdf_to_jpg", "name": "PDF to JPG (ZIP)"},
            {"id": "pdf_to_png", "name": "PDF to PNG (ZIP)"},
            {"id": "pdf_to_docx", "name": "PDF to Word (.docx)"},
            {"id": "split_pdf", "name": "Split PDF (Extract Pages)"}
        ]
        if len(extensions) > 1:
            ops.append({"id": "merge_pdfs", "name": "Merge PDFs"})
        return jsonify({"operations": ops, "category": "pdf"})
        
    # All files are images
    image_exts = {'jpg', 'jpeg', 'png', 'webp', 'bmp'}
    if all(ext in image_exts for ext in extensions):
        ops = [
            {"id": "img_to_png", "name": "Convert to PNG"},
            {"id": "img_to_jpg", "name": "Convert to JPG"},
            {"id": "img_to_webp", "name": "Convert to WEBP"},
            {"id": "img_to_pdf", "name": "Convert to PDF"},
            {"id": "compress_image", "name": "Compress / Resize Image"}
        ]
        return jsonify({"operations": ops, "category": "image"})
        
    # All files are Word documents
    if all(ext == 'docx' for ext in extensions):
        ops = [
            {"id": "docx_to_pdf", "name": "Word to PDF (.pdf)"}
        ]
        return jsonify({"operations": ops, "category": "docx"})
        
    return jsonify({
        "operations": [], 
        "category": "mixed", 
        "message": "Mixed or unsupported file types. Please upload files of the same category (all PDFs, all Images, or all Word docs) to view conversion options."
    })

@app.route('/api/convert', methods=['POST'])
def convert_file():
    if 'file' not in request.files:
        return jsonify({"error": "No file uploaded"}), 400
        
    file = request.files['file']
    operation = request.form.get('operation')
    output_folder = request.form.get('output_folder')
    
    if not operation:
        return jsonify({"error": "No operation specified"}), 400
        
    filename = file.filename
    ext = os.path.splitext(filename)[1].lower().replace('.', '')
    
    # Resolve output directory
    if not output_folder:
        output_folder = r"c:\Users\Swayam B Solanki\Documents\PROJECTS\PDF to JPG\converted_outputs"
    
    if not os.path.exists(output_folder):
        try:
            os.makedirs(output_folder)
        except Exception as e:
            return jsonify({"error": f"Failed to create output directory: {str(e)}"}), 500
            
    # Optional parameters
    dpi = int(request.form.get('dpi', 300))
    quality = int(request.form.get('quality', 90))
    resize_scale = int(request.form.get('resize', 100))
    pages_str = request.form.get('pages', '')
    
    with tempfile.TemporaryDirectory() as temp_dir:
        input_path = os.path.join(temp_dir, filename)
        file.save(input_path)
        
        try:
            # 1. PDF to Image (JPG/PNG)
            if operation in ['pdf_to_jpg', 'pdf_to_png']:
                fmt = 'jpg' if operation == 'pdf_to_jpg' else 'png'
                mime = 'image/jpeg' if fmt == 'jpg' else 'image/png'
                
                doc = fitz.open(input_path)
                if doc.is_encrypted:
                    return jsonify({"error": "PDF is password-protected"}), 400
                    
                pages = parse_custom_range(pages_str, len(doc))
                if not pages:
                    return jsonify({"error": "No valid pages in range"}), 400
                
                zip_io = io.BytesIO()
                with zipfile.ZipFile(zip_io, 'w') as zip_file:
                    for p in pages:
                        page = doc[p-1]
                        pix = page.get_pixmap(dpi=dpi)
                        img_data = pix.tobytes(output=fmt)
                        padded_num = str(p).zfill(3)
                        zip_file.writestr(f"page_{padded_num}.{fmt}", img_data)
                
                doc.close()
                zip_io.seek(0)
                
                # Save ZIP locally
                base_name = os.path.splitext(filename)[0]
                output_filename = f"{base_name}_pages.zip"
                output_path = os.path.join(output_folder, output_filename)
                with open(output_path, 'wb') as f:
                    f.write(zip_io.getvalue())
                zip_io.seek(0)
                
                return send_file(
                    zip_io,
                    mimetype='application/zip',
                    as_attachment=True,
                    download_name=output_filename
                )
                
            # 2. PDF to Word (DOCX)
            elif operation == 'pdf_to_docx':
                output_filename = os.path.splitext(filename)[0] + ".docx"
                output_path = os.path.join(output_folder, output_filename)
                
                # Check PDF encryption
                doc = fitz.open(input_path)
                is_encrypted = doc.is_encrypted
                doc.close()
                if is_encrypted:
                    return jsonify({"error": "PDF is password-protected"}), 400
                
                # Convert directly to output path
                cv = Converter(input_path)
                cv.convert(output_path)
                cv.close()
                
                with open(output_path, 'rb') as f:
                    file_data = f.read()
                
                return send_file(
                    io.BytesIO(file_data),
                    mimetype='application/vnd.openxmlformats-officedocument.wordprocessingml.document',
                    as_attachment=True,
                    download_name=output_filename
                )
                
            # 3. Split PDF
            elif operation == 'split_pdf':
                doc = fitz.open(input_path)
                if doc.is_encrypted:
                    return jsonify({"error": "PDF is password-protected"}), 400
                    
                pages = parse_custom_range(pages_str, len(doc))
                if not pages:
                    return jsonify({"error": "No valid pages in range"}), 400
                    
                split_doc = fitz.open()
                for p in pages:
                    split_doc.insert_pdf(doc, from_page=p-1, to_page=p-1)
                
                output_filename = os.path.splitext(filename)[0] + "_split.pdf"
                output_path = os.path.join(output_folder, output_filename)
                split_doc.save(output_path)
                
                doc.close()
                split_doc.close()
                
                with open(output_path, 'rb') as f:
                    file_data = f.read()
                    
                return send_file(
                    io.BytesIO(file_data),
                    mimetype='application/pdf',
                    as_attachment=True,
                    download_name=output_filename
                )
                
            # 4. Image to Image (JPG/PNG/WEBP)
            elif operation in ['img_to_png', 'img_to_jpg', 'img_to_webp']:
                target_fmt = operation.split('_')[-1] # 'png', 'jpg', 'webp'
                save_fmt = 'png' if target_fmt == 'png' else ('jpeg' if target_fmt == 'jpg' else 'webp')
                output_ext = 'jpg' if target_fmt == 'jpg' else target_fmt
                mime = f"image/{save_fmt}"
                
                img = Image.open(input_path)
                
                if save_fmt == 'jpeg' and img.mode in ('RGBA', 'LA'):
                    background = Image.new('RGB', img.size, (255, 255, 255))
                    background.paste(img, mask=img.split()[3])
                    img = background
                
                output_filename = os.path.splitext(filename)[0] + f".{output_ext}"
                output_path = os.path.join(output_folder, output_filename)
                img.save(output_path, format=save_fmt, quality=quality if save_fmt in ('jpeg', 'webp') else None)
                img.close()
                
                with open(output_path, 'rb') as f:
                    file_data = f.read()
                
                return send_file(
                    io.BytesIO(file_data),
                    mimetype=mime,
                    as_attachment=True,
                    download_name=output_filename
                )
                
            # 5. Image to PDF
            elif operation == 'img_to_pdf':
                img = Image.open(input_path)
                
                output_filename = os.path.splitext(filename)[0] + ".pdf"
                output_path = os.path.join(output_folder, output_filename)
                img.convert('RGB').save(output_path, format='PDF')
                img.close()
                
                with open(output_path, 'rb') as f:
                    file_data = f.read()
                
                return send_file(
                    io.BytesIO(file_data),
                    mimetype='application/pdf',
                    as_attachment=True,
                    download_name=output_filename
                )
                
            # 6. Compress / Resize Image
            elif operation == 'compress_image':
                img = Image.open(input_path)
                
                if resize_scale < 100:
                    w, h = img.size
                    nw = int(w * (resize_scale / 100.0))
                    nh = int(h * (resize_scale / 100.0))
                    img = img.resize((nw, nh), Image.Resampling.LANCZOS)
                
                save_fmt = img.format if img.format in ('PNG', 'WEBP') else 'JPEG'
                if save_fmt == 'PNG':
                    mime = 'image/png'
                    output_ext = 'png'
                elif save_fmt == 'WEBP':
                    mime = 'image/webp'
                    output_ext = 'webp'
                else:
                    mime = 'image/jpeg'
                    output_ext = 'jpg'
                    if img.mode in ('RGBA', 'LA'):
                        background = Image.new('RGB', img.size, (255, 255, 255))
                        background.paste(img, mask=img.split()[3])
                        img = background
                        
                output_filename = os.path.splitext(filename)[0] + f"_compressed.{output_ext}"
                output_path = os.path.join(output_folder, output_filename)
                img.save(output_path, format=save_fmt, quality=quality if save_fmt in ('JPEG', 'WEBP') else None)
                img.close()
                
                with open(output_path, 'rb') as f:
                    file_data = f.read()
                
                return send_file(
                    io.BytesIO(file_data),
                    mimetype=mime,
                    as_attachment=True,
                    download_name=output_filename
                )
                
            # 7. DOCX to PDF
            elif operation == 'docx_to_pdf':
                output_filename = os.path.splitext(filename)[0] + ".pdf"
                output_path = os.path.join(output_folder, output_filename)
                
                try:
                    docx2pdf.convert(input_path, output_path)
                except Exception as ex:
                    print("docx2pdf Exception:", ex)
                    return jsonify({"error": "Word-to-PDF conversion failed. Ensure Microsoft Word is installed on the host machine."}), 500
                    
                with open(output_path, 'rb') as f:
                    file_data = f.read()
                    
                return send_file(
                    io.BytesIO(file_data),
                    mimetype='application/pdf',
                    as_attachment=True,
                    download_name=output_filename
                )
                
            else:
                return jsonify({"error": f"Unsupported operation: {operation}"}), 400
                
        except Exception as e:
            import traceback
            traceback.print_exc()
            return jsonify({"error": f"Conversion error: {str(e)}"}), 500

@app.route('/api/merge', methods=['POST'])
def merge_pdfs():
    files = request.files.getlist('files')
    output_folder = request.form.get('output_folder')
    
    if not files or len(files) < 2:
        return jsonify({"error": "At least 2 PDF files are required for merging"}), 400
        
    # Resolve output directory
    if not output_folder:
        output_folder = r"c:\Users\Swayam B Solanki\Documents\PROJECTS\PDF to JPG\converted_outputs"
    
    if not os.path.exists(output_folder):
        try:
            os.makedirs(output_folder)
        except Exception as e:
            return jsonify({"error": f"Failed to create output directory: {str(e)}"}), 500
            
    with tempfile.TemporaryDirectory() as temp_dir:
        merged_doc = fitz.open()
        
        try:
            for idx, file in enumerate(files):
                temp_filename = f"part_{idx}.pdf"
                temp_path = os.path.join(temp_dir, temp_filename)
                file.save(temp_path)
                
                doc = fitz.open(temp_path)
                if doc.is_encrypted:
                    doc.close()
                    merged_doc.close()
                    return jsonify({"error": f"File '{file.filename}' is password-protected and cannot be merged"}), 400
                    
                merged_doc.insert_pdf(doc)
                doc.close()
                
            output_filename = "merged_documents.pdf"
            output_path = os.path.join(output_folder, output_filename)
            merged_doc.save(output_path)
            merged_doc.close()
            
            with open(output_path, 'rb') as f:
                file_data = f.read()
            output_io = io.BytesIO(file_data)
            
            return send_file(
                output_io,
                mimetype='application/pdf',
                as_attachment=True,
                download_name=output_filename
            )
            
        except Exception as e:
            return jsonify({"error": f"Merge error: {str(e)}"}), 500

if __name__ == '__main__':
    app.run(port=8000, debug=True)
