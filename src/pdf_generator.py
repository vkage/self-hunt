#!/usr/bin/env python3
"""
pdf_generator.py - Generates printable, highly-styled PDFs of workout logs and analytics charts.
Supports switchable engines: ReportLab (vector template) vs Weasyprint (HTML/CSS).
"""
import os
import sys
import json
import tempfile
import pandas as pd
from datetime import datetime

# ReportLab Imports
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak, KeepTogether
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch

SETTINGS_FILE = "settings.json"
TEMPLATES_DIR = "templates"
OUTPUT_PDF = "selfhunt_worklog.pdf"

# Color constants for theme
COLOR_PRIMARY = "#2A4D69"
COLOR_SECONDARY = "#4B86B4"
COLOR_ACCENT = "#ADCBE3"

def load_settings():
    """Load settings.json, falling back to defaults if not found."""
    if os.path.exists(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, "r") as f:
                return json.load(f)
        except Exception:
            pass
    return {"pdf": {"engine": "reportlab"}}

def load_data():
    """Load workouts, cardio, and metrics CSVs into Pandas DataFrames."""
    workouts_path = os.path.join(TEMPLATES_DIR, "workouts.csv")
    cardio_path = os.path.join(TEMPLATES_DIR, "cardio.csv")
    metrics_path = os.path.join(TEMPLATES_DIR, "daily_metrics.csv")
    
    # Read workouts
    if os.path.exists(workouts_path):
        w_df = pd.read_csv(workouts_path)
        w_df['date'] = pd.to_datetime(w_df['date'])
    else:
        w_df = pd.DataFrame()
        
    # Read cardio
    if os.path.exists(cardio_path):
        c_df = pd.read_csv(cardio_path)
        c_df['date'] = pd.to_datetime(c_df['date'])
    else:
        c_df = pd.DataFrame()
        
    # Read metrics
    if os.path.exists(metrics_path):
        m_df = pd.read_csv(metrics_path)
        m_df['date'] = pd.to_datetime(m_df['date'])
    else:
        m_df = pd.DataFrame()
        
    return w_df, c_df, m_df

def generate_charts(w_df, c_df, m_df, temp_dir):
    """Generate Matplotlib progress charts and save them in the temp directory."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import matplotlib.dates as mdates
    plt.style.use('seaborn-v0_8-whitegrid' if 'seaborn-v0_8-whitegrid' in plt.style.available else 'default')
    
    plot_paths = {}
    
    # 1. Weight Trend Plot
    if not m_df.empty and 'morning_weight_kg' in m_df.columns and m_df['morning_weight_kg'].notna().any():
        df_weight = m_df[m_df['morning_weight_kg'].notna()].sort_values('date')
        fig, ax = plt.subplots(figsize=(6, 2.5), dpi=300)
        ax.plot(df_weight['date'], df_weight['morning_weight_kg'], marker='o', color=COLOR_PRIMARY, linewidth=2, label='Weight')
        ax.set_title("Morning Weight Trend (kg)", fontsize=10, fontweight='bold', color=COLOR_PRIMARY)
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%m-%d'))
        ax.tick_params(labelsize=8)
        fig.tight_layout()
        path = os.path.join(temp_dir, "weight_trend.png")
        fig.savefig(path, bbox_inches='tight')
        plt.close(fig)
        plot_paths['weight'] = path

    # 2. Steps History Bar Plot
    if not m_df.empty and 'steps' in m_df.columns and m_df['steps'].notna().any():
        df_steps = m_df[m_df['steps'].notna()].sort_values('date')
        fig, ax = plt.subplots(figsize=(6, 2.5), dpi=300)
        ax.bar(df_steps['date'], df_steps['steps'], color=COLOR_SECONDARY, alpha=0.6, label='Daily Steps')
        # 7-day rolling average
        if len(df_steps) >= 3:
            df_steps['rolling_steps'] = df_steps['steps'].rolling(window=7, min_periods=1).mean()
            ax.plot(df_steps['date'], df_steps['rolling_steps'], color=COLOR_PRIMARY, linewidth=2, label='7d Avg')
        ax.set_title("Daily Step Count", fontsize=10, fontweight='bold', color=COLOR_PRIMARY)
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%m-%d'))
        ax.tick_params(labelsize=8)
        ax.legend(fontsize=8, loc='upper left')
        fig.tight_layout()
        path = os.path.join(temp_dir, "steps_trend.png")
        fig.savefig(path, bbox_inches='tight')
        plt.close(fig)
        plot_paths['steps'] = path

    # 3. Strength Progress (Estimated 1RM for Key Lifts)
    if not w_df.empty and 'estimated_1rm' in w_df.columns:
        # Group by exercise and date, get max 1RM
        df_lift = w_df.dropna(subset=['estimated_1rm'])
        lifts = df_lift['exercise_name'].value_counts().index[:3] # top 3 exercises
        
        if len(lifts) > 0:
            fig, ax = plt.subplots(figsize=(6, 2.5), dpi=300)
            for lift in lifts:
                df_single = df_lift[df_lift['exercise_name'] == lift].groupby('date')['estimated_1rm'].max().reset_index().sort_values('date')
                ax.plot(df_single['date'], df_single['estimated_1rm'], marker='s', label=lift, linewidth=1.5)
            ax.set_title("Strength Progression (Est. 1RM)", fontsize=10, fontweight='bold', color=COLOR_PRIMARY)
            ax.xaxis.set_major_formatter(mdates.DateFormatter('%m-%d'))
            ax.tick_params(labelsize=8)
            ax.legend(fontsize=8, loc='upper left')
            fig.tight_layout()
            path = os.path.join(temp_dir, "strength_trend.png")
            fig.savefig(path, bbox_inches='tight')
            plt.close(fig)
            plot_paths['strength'] = path
            
    return plot_paths

def build_reportlab_pdf(w_df, c_df, m_df, plot_paths, output_path):
    """Compile PDF report using ReportLab vector engine."""
    doc = SimpleDocTemplate(
        output_path,
        pagesize=letter,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36
    )
    
    styles = getSampleStyleSheet()
    
    # Custom Typography Styles
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=20,
        leading=24,
        textColor=colors.HexColor(COLOR_PRIMARY),
        alignment=0, # Left aligned
        spaceAfter=15
    )
    
    h1_style = ParagraphStyle(
        'H1',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=14,
        leading=18,
        textColor=colors.HexColor(COLOR_PRIMARY),
        spaceBefore=12,
        spaceAfter=6
    )
    
    body_style = ParagraphStyle(
        'Body',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#333333")
    )
    
    table_text_style = ParagraphStyle(
        'TableText',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8,
        leading=10
    )

    table_header_style = ParagraphStyle(
        'TableHeader',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8,
        leading=10,
        textColor=colors.white
    )

    story = []
    
    # Header Title
    story.append(Paragraph("selfhunt Health & Fitness Journal", title_style))
    story.append(Paragraph(f"Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M')}", body_style))
    story.append(Spacer(1, 10))
    
    # Summary Dashboard
    summary_data = [
        [
            Paragraph("<b>Weight Logged:</b> Yes" if not m_df.empty else "<b>Weight Logged:</b> No", body_style),
            Paragraph(f"<b>Avg Steps:</b> {int(m_df['steps'].mean()) if not m_df.empty and 'steps' in m_df.columns else 0}", body_style)
        ],
        [
            Paragraph(f"<b>Avg Sleep:</b> {round(m_df['sleep_hours'].mean(), 1) if not m_df.empty and 'sleep_hours' in m_df.columns else 0}h", body_style),
            Paragraph(f"<b>Total Workouts:</b> {len(w_df['date'].unique()) if not w_df.empty else 0}", body_style)
        ]
    ]
    t_summary = Table(summary_data, colWidths=[270, 270])
    t_summary.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#F0F4F8")),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor(COLOR_ACCENT)),
        ('PADDING', (0,0), (-1,-1), 8),
        ('ALIGN', (0,0), (-1,-1), 'LEFT'),
    ]))
    story.append(t_summary)
    story.append(Spacer(1, 15))
    
    # Charts Section
    if plot_paths:
        story.append(Paragraph("Progress Visualizations", h1_style))
        chart_flowables = []
        for name, path in plot_paths.items():
            img = Image(path, width=5.0*inch, height=2.08*inch)
            chart_flowables.append(img)
            chart_flowables.append(Spacer(1, 8))
        story.append(KeepTogether(chart_flowables))
    
    story.append(PageBreak())
    
    # Recent Workouts Table
    if not w_df.empty:
        story.append(Paragraph("Recent Resistance Training Sets", h1_style))
        # Keep last 15 entries for display
        recent_w = w_df.sort_values(by=['date', 'time'], ascending=False).head(15)
        
        table_data = [[
            Paragraph("Date", table_header_style),
            Paragraph("Exercise", table_header_style),
            Paragraph("Equipment", table_header_style),
            Paragraph("Weight", table_header_style),
            Paragraph("Reps", table_header_style),
            Paragraph("RIR", table_header_style),
            Paragraph("1RM Est.", table_header_style),
            Paragraph("Notes", table_header_style)
        ]]
        
        for idx, row in recent_w.iterrows():
            table_data.append([
                Paragraph(row['date'].strftime('%Y-%m-%d'), table_text_style),
                Paragraph(str(row['exercise_name']), table_text_style),
                Paragraph(str(row['equipment_type']), table_text_style),
                Paragraph(f"{row['weight']}", table_text_style),
                Paragraph(f"{row['reps']}", table_text_style),
                Paragraph(f"{row['rir'] if pd.notna(row['rir']) else '-'}", table_text_style),
                Paragraph(f"{row['estimated_1rm'] if pd.notna(row['estimated_1rm']) else '-'}", table_text_style),
                Paragraph(str(row['notes']) if pd.notna(row['notes']) else "", table_text_style)
            ])
            
        t_workouts = Table(table_data, colWidths=[65, 95, 60, 45, 35, 30, 50, 160])
        t_workouts.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor(COLOR_PRIMARY)),
            ('BOTTOMPADDING', (0,0), (-1,0), 5),
            ('TOPPADDING', (0,0), (-1,0), 5),
            ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#E0E0E0")),
            ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor("#F9FBFD")]),
            ('PADDING', (0,1), (-1,-1), 4),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ]))
        story.append(t_workouts)
        story.append(Spacer(1, 15))
        
    # Recent Cardio Sessions Table
    if not c_df.empty:
        story.append(Paragraph("Recent Cardio Activities", h1_style))
        recent_c = c_df.sort_values(by='date', ascending=False).head(10)
        table_data = [[
            Paragraph("Date", table_header_style),
            Paragraph("Activity", table_header_style),
            Paragraph("Duration", table_header_style),
            Paragraph("Distance", table_header_style),
            Paragraph("Avg HR", table_header_style),
            Paragraph("Calories", table_header_style),
            Paragraph("Notes", table_header_style)
        ]]
        for idx, row in recent_c.iterrows():
            table_data.append([
                Paragraph(row['date'].strftime('%Y-%m-%d'), table_text_style),
                Paragraph(str(row['activity_type']), table_text_style),
                Paragraph(f"{row['duration_minutes']} min", table_text_style),
                Paragraph(f"{row['distance_km']} km" if pd.notna(row['distance_km']) else "-", table_text_style),
                Paragraph(f"{int(row['avg_heart_rate'])}" if pd.notna(row['avg_heart_rate']) else "-", table_text_style),
                Paragraph(f"{row['calories_burned']}" if pd.notna(row['calories_burned']) else "-", table_text_style),
                Paragraph(str(row['notes']) if pd.notna(row['notes']) else "", table_text_style)
            ])
        t_cardio = Table(table_data, colWidths=[65, 80, 60, 50, 45, 50, 240])
        t_cardio.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor(COLOR_PRIMARY)),
            ('BOTTOMPADDING', (0,0), (-1,0), 5),
            ('TOPPADDING', (0,0), (-1,0), 5),
            ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#E0E0E0")),
            ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor("#F9FBFD")]),
            ('PADDING', (0,1), (-1,-1), 4),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ]))
        story.append(t_cardio)

    doc.build(story)
    print(f"ReportLab PDF compiled at: {output_path}")

def build_html_pdf(w_df, c_df, m_df, plot_paths, output_path):
    """Compile PDF using HTML templates and Weasyprint CSS formatting."""
    try:
        import weasyprint
        weasyprint_available = True
    except Exception:
        weasyprint_available = False
        
    if not weasyprint_available:
        print("Weasyprint is not installed or has missing native system dependencies (pango/cairo).")
        print("To install system dependencies, run:")
        print("  Ubuntu/WSL: sudo apt-get install libpango-1.0-0 libharfbuzz0b libpangoft2-1.0-0 weasyprint")
        print("Falling back to ReportLab...")
        return False
        
    print("Compiling PDF with Weasyprint HTML engine...")
    
    # Calculate stats
    avg_steps = int(m_df['steps'].mean()) if not m_df.empty and 'steps' in m_df.columns else 0
    avg_sleep = round(m_df['sleep_hours'].mean(), 1) if not m_df.empty and 'sleep_hours' in m_df.columns else 0
    total_workouts = len(w_df['date'].unique()) if not w_df.empty else 0
    
    recent_workouts_html = ""
    if not w_df.empty:
        recent_w = w_df.sort_values(by=['date', 'time'], ascending=False).head(15)
        for idx, r in recent_w.iterrows():
            recent_workouts_html += f"""
            <tr>
                <td>{r['date'].strftime('%Y-%m-%d')}</td>
                <td>{r['exercise_name']}</td>
                <td>{r['equipment_type']}</td>
                <td>{r['weight']}</td>
                <td>{r['reps']}</td>
                <td>{r['rir'] if pd.notna(r['rir']) else '-'}</td>
                <td>{r['estimated_1rm'] if pd.notna(r['estimated_1rm']) else '-'}</td>
                <td>{r['notes'] if pd.notna(r['notes']) else ''}</td>
            </tr>
            """
            
    recent_cardio_html = ""
    if not c_df.empty:
        recent_c = c_df.sort_values(by='date', ascending=False).head(10)
        for idx, r in recent_c.iterrows():
            recent_cardio_html += f"""
            <tr>
                <td>{r['date'].strftime('%Y-%m-%d')}</td>
                <td>{r['activity_type']}</td>
                <td>{r['duration_minutes']} min</td>
                <td>{r['distance_km']} km</td>
                <td>{r['avg_heart_rate'] if pd.notna(r['avg_heart_rate']) else '-'}</td>
                <td>{r['calories_burned'] if pd.notna(r['calories_burned']) else '-'}</td>
                <td>{r['notes'] if pd.notna(r['notes']) else ''}</td>
            </tr>
            """

    charts_html = ""
    for name, path in plot_paths.items():
        # Absolute local path is needed by Weasyprint to pull local images
        abs_path = os.path.abspath(path)
        charts_html += f'<div class="chart-container"><img class="chart-img" src="file://{abs_path}" /></div>'

    html_content = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <style>
            @page {{
                size: letter;
                margin: 15mm;
                @bottom-right {{
                    content: "Page " counter(page);
                    font-family: Arial, sans-serif;
                    font-size: 8pt;
                    color: #777;
                }}
            }}
            body {{
                font-family: Arial, sans-serif;
                color: #333;
                line-height: 1.4;
            }}
            .header {{
                border-bottom: 2px solid {COLOR_PRIMARY};
                padding-bottom: 5px;
                margin-bottom: 15px;
            }}
            h1 {{
                color: {COLOR_PRIMARY};
                margin: 0 0 5px 0;
                font-size: 24px;
            }}
            h2 {{
                color: {COLOR_PRIMARY};
                font-size: 16px;
                margin-top: 20px;
                margin-bottom: 8px;
                border-bottom: 1px solid #ddd;
                padding-bottom: 3px;
            }}
            .meta {{
                font-size: 10px;
                color: #666;
            }}
            .dashboard {{
                display: flex;
                background-color: #F0F4F8;
                border: 1px solid {COLOR_ACCENT};
                border-radius: 4px;
                padding: 10px;
                margin-bottom: 20px;
            }}
            .dash-card {{
                flex: 1;
                text-align: center;
                border-right: 1px solid #ddd;
            }}
            .dash-card:last-child {{
                border-right: none;
            }}
            .dash-label {{
                font-size: 10px;
                font-weight: bold;
                color: #666;
                text-transform: uppercase;
            }}
            .dash-val {{
                font-size: 16px;
                font-weight: bold;
                color: {COLOR_PRIMARY};
            }}
            table {{
                width: 100%;
                border-collapse: collapse;
                font-size: 8.5pt;
                margin-bottom: 15px;
            }}
            th {{
                background-color: {COLOR_PRIMARY};
                color: white;
                text-align: left;
                padding: 5px;
                font-weight: bold;
            }}
            td {{
                padding: 5px;
                border-bottom: 1px solid #E0E0E0;
            }}
            tr:nth-child(even) td {{
                background-color: #F9FBFD;
            }}
            .chart-gallery {{
                page-break-inside: avoid;
                margin-top: 15px;
            }}
            .chart-container {{
                text-align: center;
                margin-bottom: 15px;
                page-break-inside: avoid;
            }}
            .chart-img {{
                width: 90%;
                max-width: 500px;
            }}
            .page-break {{
                page-break-before: always;
            }}
        </style>
    </head>
    <body>
        <div class="header">
            <h1>selfhunt Health & Fitness Journal</h1>
            <div class="meta">Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}</div>
        </div>
        
        <div class="dashboard">
            <div class="dash-card">
                <div class="dash-label">Avg Daily Steps</div>
                <div class="dash-val">{avg_steps}</div>
            </div>
            <div class="dash-card">
                <div class="dash-label">Avg Sleep Score</div>
                <div class="dash-val">{avg_sleep}h</div>
            </div>
            <div class="dash-card">
                <div class="dash-label">Total Workouts</div>
                <div class="dash-val">{total_workouts}</div>
            </div>
        </div>
        
        <h2>Visual Analytics</h2>
        <div class="chart-gallery">
            {charts_html}
        </div>
        
        <div class="page-break"></div>
        
        <h2>Recent Workouts Log</h2>
        <table>
            <thead>
                <tr>
                    <th>Date</th>
                    <th>Exercise</th>
                    <th>Equipment</th>
                    <th>Weight</th>
                    <th>Reps</th>
                    <th>RIR</th>
                    <th>Est. 1RM</th>
                    <th>Notes</th>
                </tr>
            </thead>
            <tbody>
                {recent_workouts_html}
            </tbody>
        </table>
        
        <h2>Recent Cardio Log</h2>
        <table>
            <thead>
                <tr>
                    <th>Date</th>
                    <th>Activity</th>
                    <th>Duration</th>
                    <th>Distance</th>
                    <th>Avg HR</th>
                    <th>Calories</th>
                    <th>Notes</th>
                </tr>
            </thead>
            <tbody>
                {recent_cardio_html}
            </tbody>
        </table>
    </body>
    </html>
    """
    
    try:
        import weasyprint
        weasyprint.HTML(string=html_content).write_pdf(output_path)
        print(f"Weasyprint PDF compiled at: {output_path}")
        return True
    except Exception as e:
        print(f"Weasyprint compilation failed: {e}. Falling back to ReportLab...")
        return False

def main():
    settings = load_settings()
    pdf_engine = settings.get("pdf", {}).get("engine", "reportlab").lower()
    
    print("Loading datasets...")
    w_df, c_df, m_df = load_data()
    
    if w_df.empty and c_df.empty and m_df.empty:
        print("No training logs or metric logs found in templates directory. Add some logs first.")
        sys.exit(1)
        
    with tempfile.TemporaryDirectory() as temp_dir:
        print("Generating progress charts...")
        plot_paths = generate_charts(w_df, c_df, m_df, temp_dir)
        
        # Determine engine and execute
        success = False
        if pdf_engine == "html":
            success = build_html_pdf(w_df, c_df, m_df, plot_paths, OUTPUT_PDF)
            
        if not success:
            # Default or fallback engine
            build_reportlab_pdf(w_df, c_df, m_df, plot_paths, OUTPUT_PDF)
            
    print(f"Compilation finished. PDF generated at: {os.path.abspath(OUTPUT_PDF)}")

if __name__ == "__main__":
    main()
