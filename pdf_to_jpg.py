import fitz  # PyMuPDF
import os
import threading
import customtkinter as ctk
from tkinter import filedialog, messagebox

# Set appearance mode and color theme
ctk.set_appearance_mode("System")  # Modes: "System" (standard), "Dark", "Light"
ctk.set_default_color_theme("blue")  # Themes: "blue" (standard), "green", "dark-blue"

class PDFToJPGApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        
        self.title("PDF to JPG Converter")
        
        # Center the window on the screen
        width = 620
        height = 460
        screen_width = self.winfo_screenwidth()
        screen_height = self.winfo_screenheight()
        x = (screen_width // 2) - (width // 2)
        y = (screen_height // 2) - (height // 2)
        self.geometry(f"{width}x{height}+{x}+{y}")
        self.resizable(False, False)
        
        # Configure layout grids
        self.grid_columnconfigure(0, weight=1)
        
        # Header Section
        self.header_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.header_frame.grid(row=0, column=0, padx=25, pady=(25, 10), sticky="ew")
        
        self.title_label = ctk.CTkLabel(
            self.header_frame, 
            text="📄 PDF to JPG Converter", 
            font=ctk.CTkFont(size=26, weight="bold")
        )
        self.title_label.pack(anchor="w")
        
        self.subtitle_label = ctk.CTkLabel(
            self.header_frame, 
            text="Convert PDF document pages into high-quality JPG images.", 
            font=ctk.CTkFont(size=13),
            text_color="gray"
        )
        self.subtitle_label.pack(anchor="w", pady=(2, 0))
        
        # Main form container frame
        self.form_frame = ctk.CTkFrame(self)
        self.form_frame.grid(row=1, column=0, padx=25, pady=10, sticky="nsew")
        self.form_frame.grid_columnconfigure(0, weight=1)
        
        # Row 1: PDF Selection
        self.pdf_label = ctk.CTkLabel(self.form_frame, text="PDF File:", font=ctk.CTkFont(weight="bold"))
        self.pdf_label.grid(row=0, column=0, padx=20, pady=(15, 2), sticky="w")
        
        self.pdf_entry_frame = ctk.CTkFrame(self.form_frame, fg_color="transparent")
        self.pdf_entry_frame.grid(row=1, column=0, padx=20, pady=(0, 10), sticky="ew")
        self.pdf_entry_frame.grid_columnconfigure(0, weight=1)
        
        self.pdf_entry = ctk.CTkEntry(self.pdf_entry_frame, placeholder_text="Select a PDF file...")
        self.pdf_entry.grid(row=0, column=0, sticky="ew", padx=(0, 10))
        
        self.pdf_btn = ctk.CTkButton(self.pdf_entry_frame, text="Browse...", width=90, command=self.browse_pdf)
        self.pdf_btn.grid(row=0, column=1)
        
        # Row 2: Output Folder Selection
        self.output_label = ctk.CTkLabel(self.form_frame, text="Output Folder:", font=ctk.CTkFont(weight="bold"))
        self.output_label.grid(row=2, column=0, padx=20, pady=(5, 2), sticky="w")
        
        self.output_entry_frame = ctk.CTkFrame(self.form_frame, fg_color="transparent")
        self.output_entry_frame.grid(row=3, column=0, padx=20, pady=(0, 10), sticky="ew")
        self.output_entry_frame.grid_columnconfigure(0, weight=1)
        
        self.output_entry = ctk.CTkEntry(self.output_entry_frame, placeholder_text="Select folder to save JPGs...")
        self.output_entry.grid(row=0, column=0, sticky="ew", padx=(0, 10))
        
        self.output_btn = ctk.CTkButton(self.output_entry_frame, text="Browse...", width=90, command=self.browse_output)
        self.output_btn.grid(row=0, column=1)
        
        # Row 3: DPI and Resolution Options
        self.options_frame = ctk.CTkFrame(self.form_frame, fg_color="transparent")
        self.options_frame.grid(row=4, column=0, padx=20, pady=(5, 15), sticky="ew")
        
        self.dpi_label = ctk.CTkLabel(self.options_frame, text="Resolution (DPI):", font=ctk.CTkFont(weight="bold"))
        self.dpi_label.pack(side="left", padx=(0, 10))
        
        self.dpi_var = ctk.StringVar(value="300")
        self.dpi_menu = ctk.CTkOptionMenu(
            self.options_frame, 
            values=["150", "300", "600"], 
            variable=self.dpi_var, 
            width=100
        )
        self.dpi_menu.pack(side="left")
        
        # Row 4: Convert Button
        self.convert_btn = ctk.CTkButton(
            self, 
            text="Convert PDF to JPG", 
            font=ctk.CTkFont(size=15, weight="bold"), 
            height=42, 
            command=self.start_conversion
        )
        self.convert_btn.grid(row=2, column=0, padx=25, pady=(15, 10), sticky="ew")
        
        # Row 5: Progress and Status Section
        self.status_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.status_frame.grid(row=3, column=0, padx=25, pady=(5, 20), sticky="ew")
        self.status_frame.grid_columnconfigure(0, weight=1)
        
        self.progress_bar = ctk.CTkProgressBar(self.status_frame)
        self.progress_bar.grid(row=0, column=0, columnspan=2, padx=5, pady=(5, 8), sticky="ew")
        self.progress_bar.set(0)
        
        self.status_label = ctk.CTkLabel(self.status_frame, text="Status: Ready", font=ctk.CTkFont(size=12))
        self.status_label.grid(row=1, column=0, padx=5, sticky="w")
        
        self.open_folder_btn = ctk.CTkButton(
            self.status_frame, 
            text="Open Folder", 
            width=110, 
            height=26,
            font=ctk.CTkFont(size=12, weight="bold"),
            command=self.open_folder, 
            fg_color="#10ac84", 
            hover_color="#0e906f"
        )
        # Hidden initially
        self.open_folder_btn.grid_forget()
        
        self.last_output_folder = None
        self.conversion_thread = None

    def browse_pdf(self):
        file_path = filedialog.askopenfilename(
            title="Select PDF File",
            filetypes=[("PDF files", "*.pdf"), ("All files", "*.*")]
        )
        if file_path:
            self.pdf_entry.delete(0, ctk.END)
            self.pdf_entry.insert(0, file_path)
            
            # Auto-fill output directory next to PDF
            pdf_dir = os.path.dirname(file_path)
            pdf_name = os.path.splitext(os.path.basename(file_path))[0]
            default_output = os.path.join(pdf_dir, f"{pdf_name}_images")
            
            self.output_entry.delete(0, ctk.END)
            self.output_entry.insert(0, default_output)

    def browse_output(self):
        folder_path = filedialog.askdirectory(title="Select Output Folder")
        if folder_path:
            self.output_entry.delete(0, ctk.END)
            self.output_entry.insert(0, folder_path)

    def toggle_ui_state(self, state):
        self.pdf_entry.configure(state=state)
        self.pdf_btn.configure(state=state)
        self.output_entry.configure(state=state)
        self.output_btn.configure(state=state)
        self.dpi_menu.configure(state=state)
        self.convert_btn.configure(state=state)

    def update_progress(self, progress, status_text):
        self.after(0, lambda: self._update_progress_ui(progress, status_text))
        
    def _update_progress_ui(self, progress, status_text):
        self.progress_bar.set(progress)
        self.status_label.configure(text=status_text)
        
    def conversion_done(self, output_folder):
        self.after(0, lambda: self._conversion_done_ui(output_folder))
        
    def _conversion_done_ui(self, output_folder):
        self.toggle_ui_state("normal")
        self.progress_bar.set(1.0)
        self.status_label.configure(text="Status: Conversion completed successfully!", text_color="#10ac84")
        self.open_folder_btn.grid(row=1, column=1, padx=5, sticky="e")
        self.last_output_folder = output_folder
        messagebox.showinfo("Success", f"Conversion completed successfully!\nImages saved to:\n{output_folder}")
        
    def conversion_failed(self, error_message):
        self.after(0, lambda: self._conversion_failed_ui(error_message))
        
    def _conversion_failed_ui(self, error_message):
        self.toggle_ui_state("normal")
        self.progress_bar.set(0)
        self.status_label.configure(text="Status: Conversion failed.", text_color="#ee5253")
        messagebox.showerror("Error", f"An error occurred during conversion:\n{error_message}")

    def open_folder(self):
        if self.last_output_folder and os.path.exists(self.last_output_folder):
            try:
                os.startfile(self.last_output_folder)
            except Exception as e:
                messagebox.showerror("Error", f"Could not open folder:\n{str(e)}")
        else:
            messagebox.showerror("Error", "Output folder path is invalid or does not exist.")

    def start_conversion(self):
        pdf_path = self.pdf_entry.get().strip()
        output_folder = self.output_entry.get().strip()
        dpi_str = self.dpi_var.get()
        
        if not pdf_path:
            messagebox.showerror("Error", "Please select a PDF file.")
            return
        
        if not os.path.exists(pdf_path):
            messagebox.showerror("Error", f"PDF file does not exist:\n{pdf_path}")
            return
            
        if not output_folder:
            messagebox.showerror("Error", "Please select or enter an output folder.")
            return
            
        try:
            dpi = int(dpi_str)
        except ValueError:
            dpi = 300
            
        self.toggle_ui_state("disabled")
        self.progress_bar.set(0)
        # Restore normal label color when starting fresh
        self.status_label.configure(text="Status: Initializing...", text_color=ctk.ThemeManager.theme["CTkLabel"]["text_color"])
        self.open_folder_btn.grid_forget()
        
        self.conversion_thread = threading.Thread(
            target=self.run_conversion,
            args=(pdf_path, output_folder, dpi),
            daemon=True
        )
        self.conversion_thread.start()

    def run_conversion(self, pdf_path, output_folder, dpi):
        try:
            try:
                pdf_doc = fitz.open(pdf_path)
            except Exception as e:
                self.conversion_failed(f"Failed to open PDF file: {str(e)}")
                return
                
            if pdf_doc.is_encrypted:
                self.conversion_failed("The selected PDF is password-protected. Password protection is not supported.")
                pdf_doc.close()
                return
                
            num_pages = len(pdf_doc)
            if num_pages == 0:
                self.conversion_failed("The selected PDF contains no pages.")
                pdf_doc.close()
                return
                
            # Create output directory
            try:
                if not os.path.exists(output_folder):
                    os.makedirs(output_folder)
            except Exception as e:
                self.conversion_failed(f"Failed to create output folder:\n{str(e)}")
                pdf_doc.close()
                return
                
            # Loop through pages and convert
            for page_num in range(num_pages):
                # Calculate progress and update UI
                progress = page_num / num_pages
                status_text = f"Status: Converting page {page_num + 1} of {num_pages}..."
                self.update_progress(progress, status_text)
                
                try:
                    page = pdf_doc[page_num]
                    pix = page.get_pixmap(dpi=dpi)
                    output_path = os.path.join(output_folder, f"page_{page_num + 1}.jpg")
                    pix.save(output_path)
                except Exception as e:
                    self.conversion_failed(f"Failed writing page {page_num + 1}:\n{str(e)}")
                    pdf_doc.close()
                    return
            
            pdf_doc.close()
            self.conversion_done(output_folder)
            
        except Exception as e:
            self.conversion_failed(f"Unexpected error: {str(e)}")

if __name__ == "__main__":
    app = PDFToJPGApp()
    app.mainloop()
