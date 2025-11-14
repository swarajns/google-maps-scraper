import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Alignment

print(f"\n{'='*60}")
print(f"✉️  GITEX EMAIL CONTENT GENERATOR")
print(f"{'='*60}\n")

input_file = 'gitex_separated.xlsx'
output_file = 'gitex_with_mail_content.xlsx'

# Email template
def generate_email(company_name):
    """Generate personalized email content"""
    
    email_template = f"""Hi,

All the best to you and the {company_name} team for GITEX! 🎉

We know how hectic things can get right before the event.
I'm Swaraj from Creative Wired — we help tech brands like yours amplify their visibility at expos and convert event leads into long-term clients through performance-driven marketing.

If you need any quick, last-minute support before GITEX — like polishing your website, creating social media visuals, or designing booth materials — we'd be happy to jump in and help right away.

Wishing you great success and meaningful connections at GITEX!

Warm regards,
Swaraj
Founder, Creative Wired"""
    
    return email_template


print(f"📖 Reading {input_file}...")

# Read both sheets
with pd.ExcelFile(input_file) as xls:
    sheet_names = xls.sheet_names
    print(f"✓ Found sheets: {', '.join(sheet_names)}\n")
    
    sheets_data = {}
    
    for sheet_name in sheet_names:
        df = pd.read_excel(xls, sheet_name=sheet_name)
        
        print(f"Processing '{sheet_name}': {len(df)} rows")
        
        # Get company names from Column A
        if len(df.columns) > 0:
            df['Mail Content'] = df.iloc[:, 0].apply(
                lambda name: generate_email(str(name).strip()) if pd.notna(name) and str(name).strip() else ''
            )
            
            print(f"  ✓ Added 'Mail Content' column")
            sheets_data[sheet_name] = df
        else:
            sheets_data[sheet_name] = df
        
        print()

# Save to Excel
print(f"💾 Saving to {output_file}...")

with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
    for sheet_name, df in sheets_data.items():
        df.to_excel(writer, sheet_name=sheet_name, index=False)

# Format the Mail Content column
print(f"🎨 Formatting columns...")

wb = load_workbook(output_file)

for sheet_name in wb.sheetnames:
    ws = wb[sheet_name]
    
    # Find Mail Content column
    mail_content_col = None
    for col_idx, cell in enumerate(ws[1], 1):
        if cell.value == 'Mail Content':
            mail_content_col = col_idx
            break
    
    if mail_content_col:
        # Set column width
        column_letter = ws.cell(1, mail_content_col).column_letter
        ws.column_dimensions[column_letter].width = 80
        
        # Set text wrapping and alignment
        for row in range(2, ws.max_row + 1):
            cell = ws.cell(row, mail_content_col)
            cell.alignment = Alignment(wrap_text=True, vertical='top')

wb.save(output_file)

print(f"\n{'='*60}")
print(f"✅ COMPLETE!")
print(f"{'='*60}")
print(f"📄 Output: {output_file}")
print(f"📊 Sheets updated: {', '.join(sheets_data.keys())}")
print(f"✉️  Mail Content column added with personalized emails")
print(f"🎨 Column formatted with text wrapping")
print(f"{'='*60}\n")

# Show statistics
total_emails = sum(len(df) for df in sheets_data.values())
print(f"📊 Total emails generated: {total_emails}")

# Show sample
print(f"\n📧 Sample email:\n")
if len(sheets_data) > 0:
    first_sheet = list(sheets_data.values())[0]
    if len(first_sheet) > 0:
        sample_company = first_sheet.iloc[0, 0]
        sample_email = first_sheet.iloc[0, -1]
        print(f"Company: {sample_company}")
        print(f"\n{sample_email}\n")
