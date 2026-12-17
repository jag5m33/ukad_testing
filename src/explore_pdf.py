import sys 
import pdfplumber

path = sys.argv[1]
page_no = int(sys.argv[2]) # page number show in pdf_viewer)


with pdfplumber.open(path) as pdf:
    print("pages:", len(pdf.pages))
    page = pdf.pages[page_no-1] # since python starts the counter from 0
    tables = page.extract_tables()
    print("tables found in pdf:", len(tables))
    for i , table in enumerate(tables):
        print(f" table {i}: {len(table)} rows")
        for row in table:
            print(row)
## since the PDF has no grid line sthe tables found in the pdf are 0 therefore switch the processing raw text data and extract it via this method 

print(f" raw test method ")

print(page.extract_text())
settings = {'vertical_strategy': "text", 
            "horizontal_strategy": "text"}
for row in page.extract_table(settings) or []:
    print(row)