with open(r'C:\Users\avasy\OneDrive\Desktop\legal\legalsafety-main-check\describe-problem.html', 'r', encoding='utf-8') as f:
    content = f.read()

idx = content.find('Processing & Legal DNA Generation Simulation')
with open(r'C:\Users\avasy\OneDrive\Desktop\legal\legalsafety-main-check\debug_out.txt', 'w', encoding='utf-8') as f:
    f.write(content[idx:idx+5000])
print('Done')