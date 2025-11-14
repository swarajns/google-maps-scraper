import pandas as pd
import re

print(f"\n{'='*60}")
print(f"📧 EMAIL SEPARATOR - Column Q Check")
print(f"{'='*60}\n")

input_file = 'gitex_emails_columns.csv'  # Change to your file
output_file = 'gitex_separated.xlsx'

print(f"📖 Reading {input_file}...")
df = pd.read_csv(input_file)

print(f"✓ Found {len(df)} rows with {len(df.columns)} columns\n")

# Column Q = index 16 (A=0, B=1, ... Q=16)
email_column = 16

# Check if column Q exists
if len(df.columns) <= email_column:
    print(f"❌ Error: File only has {len(df.columns)} columns. Column Q (index 16) doesn't exist.")
    print(f"Available columns: {chr(65)} to {chr(65 + len(df.columns) - 1)}")
    exit()

column_name = df.columns[email_column]
print(f"✓ Using Column Q (index {email_column}): '{column_name}'\n")

# Email validation regex
EMAIL_PATTERN = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'

def has_valid_email(value):
    """Check if Column Q has a valid email"""
    if pd.isna(value):
        return False
    
    value_str = str(value).strip().lower()
    
    # Empty or invalid
    if not value_str or value_str in ['nan', '', 'none']:
        return False
    
    # Exclude "no email" phrases
    if any(phrase in value_str for phrase in ['no email', 'no website', 'not found', 'no data']):
        return False
    
    # Find emails using regex
    emails = re.findall(EMAIL_PATTERN, value_str)
    
    # Filter out file extensions
    valid_emails = [e for e in emails if not any(ext in e.lower() for ext in [
        '.png', '.jpg', '.jpeg', '.gif', '.css', '.js', '.svg', '.ico', '.pdf', '.woff', '.ttf'
    ])]
    
    return len(valid_emails) > 0

# Separate based on Column Q
print("🔍 Analyzing Column Q for emails...\n")

df_with_emails = df[df.iloc[:, email_column].apply(has_valid_email)].copy()
df_without_emails = df[~df.iloc[:, email_column].apply(has_valid_email)].copy()

print(f"✅ Rows WITH email in Column Q: {len(df_with_emails)}")
print(f"❌ Rows WITHOUT email in Column Q: {len(df_without_emails)}")

# Show samples
print(f"\n📋 Sample verification:\n")
print("WITH emails (Column Q samples):")
for i in range(min(5, len(df_with_emails))):
    val = df_with_emails.iloc[i, email_column]
    org = df_with_emails.iloc[i, 0] if len(df_with_emails.columns) > 0 else "N/A"
    print(f"  {i+1}. {org[:30]:<30} → {val}")

print("\nWITHOUT emails (Column Q samples):")
for i in range(min(5, len(df_without_emails))):
    val = df_without_emails.iloc[i, email_column]
    org = df_without_emails.iloc[i, 0] if len(df_without_emails.columns) > 0 else "N/A"
    print(f"  {i+1}. {org[:30]:<30} → {val}")

# Save to Excel
print(f"\n💾 Saving to {output_file}...")

with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
    df_with_emails.to_excel(writer, sheet_name='With Emails', index=False)
    df_without_emails.to_excel(writer, sheet_name='Without Emails', index=False)

print(f"\n{'='*60}")
print(f"✅ COMPLETE!")
print(f"{'='*60}")
print(f"📄 Output: {output_file}")
print(f"📊 Sheet 1 'With Emails': {len(df_with_emails)} rows")
print(f"📊 Sheet 2 'Without Emails': {len(df_without_emails)} rows")
print(f"💯 Success Rate: {(len(df_with_emails) / len(df) * 100):.1f}%")
print(f"{'='*60}\n")
