import pandas as pd

# Read the CSV file
input_file = 'output.csv'
output_file = 'gitex_emails_columns.csv'

print(f"📖 Reading {input_file}...")
df = pd.read_csv(input_file)

if len(df.columns) < 7:
    print("❌ Error: No email column found")
    exit()

print(f"✓ Found {len(df)} rows\n")
print("🔄 Splitting emails into separate columns...")

# Split emails into separate columns
email_lists = []
max_emails = 0

for idx, row in df.iterrows():
    email_cell = row.iloc[6]  # Column G
    
    if pd.notna(email_cell) and str(email_cell).strip():
        emails = [e.strip() for e in str(email_cell).split(',')]
        emails = [e for e in emails if e]  # Remove empty strings
        email_lists.append(emails)
        max_emails = max(max_emails, len(emails))
    else:
        email_lists.append([])

# Create new columns for each email
for i in range(max_emails):
    df[f'Email_{i+1}'] = [emails[i] if i < len(emails) else '' for emails in email_lists]

# Remove original Email column (optional)
df = df.drop(df.columns[6], axis=1)

# Save to CSV
df.to_csv(output_file, index=False)

print(f"✅ Done!")
print(f"📊 Created {max_emails} email columns")
print(f"📄 Saved to: {output_file}")
