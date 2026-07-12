#!/usr/bin/env python3
"""
to_excel.py - Migrates CSV logs into a styled Excel workbook with live formulas.
"""
import os
import csv
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

CSV_DIR = "templates"
EXCEL_OUTPUT = "selfhunt_worklog.xlsx"

# Formatting Styles
HEADER_FONT = Font(name="Segoe UI", size=11, bold=True, color="FFFFFF")
HEADER_FILL = PatternFill(start_color="2A4D69", end_color="2A4D69", fill_type="solid") # Dark steel blue
TITLE_FONT = Font(name="Segoe UI", size=16, bold=True, color="2A4D69")
DATA_FONT = Font(name="Segoe UI", size=10)
ALIGN_CENTER = Alignment(horizontal="center", vertical="center")
ALIGN_LEFT = Alignment(horizontal="left", vertical="center")

THIN_BORDER = Border(
    left=Side(style="thin", color="E0E0E0"),
    right=Side(style="thin", color="E0E0E0"),
    top=Side(style="thin", color="E0E0E0"),
    bottom=Side(style="thin", color="E0E0E0")
)

def csv_to_list(filename):
    """Load rows of a CSV file as a list of lists, handling header row."""
    filepath = os.path.join(CSV_DIR, filename)
    if not os.path.exists(filepath):
        return []
    
    data = []
    with open(filepath, "r", newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        for row in reader:
            data.append(row)
    return data

def style_sheet(ws, title):
    """Apply basic formatting, titles, and gridlines to a worksheet."""
    ws.views.sheetView[0].showGridLines = True
    
    # Auto-adjust column widths
    for col in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col[0].column)
        for cell in col:
            # Check length of cell value string representation
            if cell.value:
                # If it's a formula, provide a default width guess
                val_str = str(cell.value)
                if val_str.startswith("="):
                    max_len = max(max_len, 12)
                else:
                    max_len = max(max_len, len(val_str))
        ws.column_dimensions[col_letter].width = max(max_len + 3, 10)

def migrate_workouts(wb):
    """Create workouts sheet and inject live volume/1RM formulas."""
    ws = wb.active
    ws.title = "Workouts Log"
    
    rows = csv_to_list("workouts.csv")
    if not rows:
        # Create empty template sheet
        headers = ["date","time","exercise_name","equipment_type","weight","barbell_weight_included","set_number","reps","rir","rpe","calculated_volume","estimated_1rm","notes"]
        ws.append(headers)
        rows = [headers]
        
    # Write headers and format them
    for col_idx, header in enumerate(rows[0], 1):
        cell = ws.cell(row=1, column=col_idx, value=header)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = ALIGN_CENTER
        cell.border = THIN_BORDER
    
    # Write data rows
    for r_idx, row in enumerate(rows[1:], 2):
        for c_idx, val in enumerate(row[:len(rows[0])], 1):
            header_name = rows[0][c_idx - 1]
            
            # Cast types appropriately
            if header_name in ["weight", "rir", "rpe"]:
                val = float(val) if val else None
            elif header_name in ["set_number", "reps"]:
                val = int(val) if val else None
            elif header_name == "barbell_weight_included":
                val = val.lower() == "true"
            
            # Formulate formulas instead of raw values
            if header_name == "calculated_volume":
                # volume = weight * reps -> Column E * Column H
                val = f"=E{r_idx}*H{r_idx}"
            elif header_name == "estimated_1rm":
                # 1RM = weight * (1 + reps/30) -> Column E * (1 + H{r_idx}/30)
                val = f"=E{r_idx}*(1+(H{r_idx}/30))"
                
            cell = ws.cell(row=r_idx, column=c_idx, value=val)
            cell.font = DATA_FONT
            cell.border = THIN_BORDER
            
            # Cell alignments and formatting
            if header_name in ["date", "time", "equipment_type", "barbell_weight_included", "set_number", "reps", "rir", "rpe"]:
                cell.alignment = ALIGN_CENTER
            else:
                cell.alignment = ALIGN_LEFT
                
            if header_name in ["weight", "calculated_volume", "estimated_1rm"]:
                cell.number_format = "0.00"

    style_sheet(ws, "Workouts Log")

def migrate_cardio(wb):
    """Create cardio sheet and populate standard cardiovascular metrics."""
    ws = wb.create_sheet(title="Cardio Log")
    rows = csv_to_list("cardio.csv")
    if not rows:
        headers = ["date","activity_type","duration_minutes","distance_km","avg_heart_rate","calories_burned","notes"]
        ws.append(headers)
        rows = [headers]
        
    for col_idx, header in enumerate(rows[0], 1):
        cell = ws.cell(row=1, column=col_idx, value=header)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = ALIGN_CENTER
        cell.border = THIN_BORDER
        
    for r_idx, row in enumerate(rows[1:], 2):
        for c_idx, val in enumerate(row[:len(rows[0])], 1):
            header_name = rows[0][c_idx - 1]
            if header_name in ["duration_minutes", "distance_km", "calories_burned"]:
                val = float(val) if val else None
            elif header_name == "avg_heart_rate":
                val = int(val) if val else None
                
            cell = ws.cell(row=r_idx, column=c_idx, value=val)
            cell.font = DATA_FONT
            cell.border = THIN_BORDER
            
            if header_name in ["date", "activity_type", "avg_heart_rate"]:
                cell.alignment = ALIGN_CENTER
            else:
                cell.alignment = ALIGN_LEFT
                
            if header_name in ["duration_minutes", "distance_km", "calories_burned"]:
                cell.number_format = "0.0"

    style_sheet(ws, "Cardio Log")

def migrate_daily_metrics(wb):
    """Create metrics sheet and populate daily weight, steps, sleep, and body measurements."""
    ws = wb.create_sheet(title="Daily Metrics")
    rows = csv_to_list("daily_metrics.csv")
    if not rows:
        headers = ["date","morning_weight_kg","steps","sleep_hours","sleep_score","resting_heart_rate",
                   "neck_cm","chest_cm","waist_cm","hips_cm","bicep_l_cm","bicep_r_cm","thigh_l_cm","thigh_r_cm","calf_l_cm","calf_r_cm","notes"]
        ws.append(headers)
        rows = [headers]
        
    for col_idx, header in enumerate(rows[0], 1):
        cell = ws.cell(row=1, column=col_idx, value=header)
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = ALIGN_CENTER
        cell.border = THIN_BORDER
        
    for r_idx, row in enumerate(rows[1:], 2):
        for c_idx, val in enumerate(row[:len(rows[0])], 1):
            header_name = rows[0][c_idx - 1]
            if header_name in ["morning_weight_kg", "sleep_hours", "neck_cm","chest_cm","waist_cm","hips_cm",
                               "bicep_l_cm","bicep_r_cm","thigh_l_cm","thigh_r_cm","calf_l_cm","calf_r_cm"]:
                val = float(val) if val else None
            elif header_name in ["steps", "sleep_score", "resting_heart_rate"]:
                val = int(val) if val else None
                
            cell = ws.cell(row=r_idx, column=c_idx, value=val)
            cell.font = DATA_FONT
            cell.border = THIN_BORDER
            
            if header_name in ["date", "steps", "sleep_score", "resting_heart_rate"]:
                cell.alignment = ALIGN_CENTER
            else:
                cell.alignment = ALIGN_LEFT
                
            if header_name == "morning_weight_kg":
                cell.number_format = "0.0"
            elif header_name.endswith("_cm"):
                cell.number_format = "0.0"

    style_sheet(ws, "Daily Metrics")

def main():
    wb = Workbook()
    
    print("Starting migration of CSV files to Excel...")
    migrate_workouts(wb)
    migrate_cardio(wb)
    migrate_daily_metrics(wb)
    
    # Save the workbook
    wb.save(EXCEL_OUTPUT)
    print(f"Excel workbook generated successfully at: {os.path.abspath(EXCEL_OUTPUT)}")

if __name__ == "__main__":
    main()
