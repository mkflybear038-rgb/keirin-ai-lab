with open("src/app.py", "r", encoding="utf-8") as f:
    code = f.read()

old_line = 'res_123 = "未確定" if not is_comp else f"{int(a1.iloc[0][\'car_number\'])}-{int(a2.iloc[0][\'car_number\'])}-{int(a3.iloc[0][\'car_number\'])}"'
new_line = 'res_123 = "未確定" if not is_comp else f"{int(a1.iloc[0][\'car_number\'])}-{int(a2.iloc[0][\'car_number\']) if not a2.empty else \'-\'}-{int(a3.iloc[0][\'car_number\']) if not a3.empty else \'-\'}"'

code = code.replace(old_line, new_line)
with open("src/app.py", "w", encoding="utf-8") as f:
    f.write(code)
print("IndexError 修正完了！")
