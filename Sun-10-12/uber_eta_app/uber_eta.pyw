"""Offline Windows desktop ETA estimator."""
import math
import tkinter as tk
from tkinter import ttk, messagebox

from eta_features import CATEGORIES
from predictor import estimate, load_model

BG = '#edf3f1'
WHITE = '#ffffff'
INK = '#17332c'
MUTED = '#526b63'
GREEN = '#08745d'
DARK = '#103c31'
FONT = 'Tahoma'

LABELS = {
    'city': ('شهر', {'Chicago': 'شیکاگو', 'London': 'لندن', 'Los Angeles': 'لس‌آنجلس', 'New York': 'نیویورک', 'San Francisco': 'سان‌فرانسیسکو'}),
    'pickup_zone_type': ('منطقه مبدأ', {'Airport': 'فرودگاه', 'Commercial': 'تجاری', 'Downtown_Core': 'مرکز شهر', 'Residential': 'مسکونی', 'Suburban': 'حومه'}),
    'dropoff_zone_type': ('منطقه مقصد', {'Airport': 'فرودگاه', 'Commercial': 'تجاری', 'Downtown_Core': 'مرکز شهر', 'Residential': 'مسکونی', 'Suburban': 'حومه'}),
    'traffic_congestion_level': ('وضعیت ترافیک', {'Low': 'کم', 'Moderate': 'متوسط', 'High': 'زیاد', 'Severe': 'شدید'}),
    'weather_condition': ('وضعیت آب‌وهوا', {'Clear': 'صاف', 'Fog': 'مه', 'Heavy_Rain': 'باران شدید', 'Rain': 'باران', 'Snow': 'برف'}),
}
DEFAULTS = {'city': 'New York', 'pickup_zone_type': 'Residential', 'dropoff_zone_type': 'Commercial',
            'traffic_congestion_level': 'Moderate', 'weather_condition': 'Clear', 'trip_distance_km': '8.5',
            'estimated_traffic_signals': '6', 'elapsed': '0', 'is_rush_hour': 0, 'road_construction': 0, 'toll_road': 0}
DIGITS = str.maketrans('۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩٫٬', '01234567890123456789.,')
PERSIAN = str.maketrans('0123456789.', '۰۱۲۳۴۵۶۷۸۹٫')


def fa(value, decimals=1):
    return f'{value:.{decimals}f}'.translate(PERSIAN)


def number(text):
    return float(text.strip().translate(DIGITS).replace(',', ''))


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.model = load_model()
        self.report = self.model['report']
        self.title('Uber ETA | تخمین زمان سفر')
        self.configure(background=BG)
        self.geometry('990x690')
        self.minsize(890, 650)
        self.variables = {}
        self.option_add('*TCombobox*Listbox.font', (FONT, 10))
        self.option_add('*TCombobox*Listbox.justify', 'right')
        style = ttk.Style(self)
        style.theme_use('clam')
        style.configure('TCombobox', padding=5, font=(FONT, 11), fieldbackground=WHITE)
        style.configure('TEntry', padding=6, fieldbackground=WHITE)
        style.configure('Action.TButton', background=GREEN, foreground=WHITE, font=(FONT, 11, 'bold'), padding=10, borderwidth=0)
        style.map('Action.TButton', background=[('active', '#0a8a6e')])
        style.configure('Reset.TButton', background='#e1ece7', foreground=INK, font=(FONT, 10), padding=9)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        self.build_header()
        self.build_body()
        self.build_footer()
        self.reset()
        self.bind('<Return>', lambda _event: self.calculate())

    def label(self, parent, text, size=11, color=INK, bold=False, bg=WHITE, **kw):
        return tk.Label(parent, text=text, font=(FONT, size, 'bold' if bold else 'normal'), fg=color, bg=bg, anchor='e', justify='right', **kw)

    def build_header(self):
        header = tk.Frame(self, background=DARK, padx=25, pady=20)
        header.grid(row=0, column=0, sticky='ew')
        header.columnconfigure(1, weight=1)
        self.label(header, 'Uber  /  ETA', 19, '#b8f2d9', True, DARK).grid(row=0, column=0, rowspan=2, sticky='w')
        self.label(header, 'تخمین هوشمند زمان رسیدن به مقصد', 19, WHITE, True, DARK).grid(row=0, column=1, sticky='e')
        self.label(header, 'پیش‌بینی مدت سفر با مدل یادگیری ماشین، بر اساس شرایط مسیر', 10, '#c3e1d5', bg=DARK).grid(row=1, column=1, sticky='e', pady=(5, 0))

    def build_body(self):
        body = tk.Frame(self, bg=BG, padx=23, pady=20)
        body.grid(row=1, column=0, sticky='nsew')
        body.columnconfigure(0, weight=2, uniform='body')
        body.columnconfigure(1, weight=3, uniform='body')
        body.rowconfigure(0, weight=1)
        self.result = tk.Frame(body, bg=WHITE, padx=20, pady=20, highlightbackground='#dbe6e1', highlightthickness=1)
        self.result.grid(row=0, column=0, sticky='nsew', padx=(0, 13))
        self.result.columnconfigure(0, weight=1)
        self.form = tk.Frame(body, bg=WHITE, padx=20, pady=18, highlightbackground='#dbe6e1', highlightthickness=1)
        self.form.grid(row=0, column=1, sticky='nsew')
        self.form.columnconfigure(0, weight=1)
        self.form.columnconfigure(1, weight=1)
        self.label(self.form, 'مشخصات سفر', 15, bold=True).grid(row=0, column=0, columnspan=2, sticky='ew')
        self.label(self.form, 'اطلاعات مسیر را پیش از حرکت وارد کنید.', 10, MUTED).grid(row=1, column=0, columnspan=2, sticky='ew', pady=(3, 10))

        self.choice('city', 2, 1)
        self.choice('traffic_congestion_level', 2, 0)
        self.choice('pickup_zone_type', 4, 1)
        self.choice('dropoff_zone_type', 4, 0)
        self.entry('trip_distance_km', 'مسافت کل مسیر (کیلومتر)', 6, 1)
        self.choice('weather_condition', 6, 0)
        self.entry('estimated_traffic_signals', 'تعداد تقریبی چراغ‌های راهنمایی', 8, 1)
        self.entry('elapsed', 'دقایق سپری‌شده از شروع سفر', 8, 0)
        flags = tk.Frame(self.form, bg=WHITE)
        flags.grid(row=10, column=0, columnspan=2, sticky='ew', pady=(12, 9))
        for key, title in [('is_rush_hour', 'ساعت اوج'), ('road_construction', 'عملیات عمرانی'), ('toll_road', 'جاده عوارضی')]:
            var = tk.IntVar(value=0)
            self.variables[key] = var
            tk.Checkbutton(flags, text=title, variable=var, font=(FONT, 10), bg=WHITE, fg=INK, activebackground=WHITE, selectcolor=WHITE).pack(side='right', padx=(0, 10))
        buttons = tk.Frame(self.form, bg=WHITE)
        buttons.grid(row=11, column=0, columnspan=2, sticky='ew', pady=(5, 8))
        buttons.columnconfigure(1, weight=1)
        ttk.Button(buttons, text='محاسبه زمان رسیدن', style='Action.TButton', command=self.calculate).grid(row=0, column=1, sticky='ew', padx=(9, 0))
        ttk.Button(buttons, text='نمونه اولیه', style='Reset.TButton', command=self.reset).grid(row=0, column=0, sticky='ew')
        self.label(self.form, 'مسافت باید برآورد مسیر جاده‌ای تا مقصد باشد. زمان سپری‌شده اختیاری است.', 9, MUTED, wraplength=430).grid(row=12, column=0, columnspan=2, sticky='ew')

        self.label(self.result, 'زمان تخمینی باقی‌مانده', 13, bold=True).grid(row=0, column=0, sticky='ew')
        self.result_value = self.label(self.result, '—', 38, GREEN, True)
        self.result_value.grid(row=1, column=0, sticky='ew', pady=(18, 0))
        self.label(self.result, 'دقیقه تا مقصد', 12, MUTED).grid(row=2, column=0, sticky='ew')
        tk.Frame(self.result, bg='#dfeae4', height=1).grid(row=3, column=0, sticky='ew', pady=17)
        self.label(self.result, 'بازه تخمینی ۹۰٪', 11, MUTED).grid(row=4, column=0, sticky='ew')
        self.range_value = self.label(self.result, '—', 20, INK, True)
        self.range_value.grid(row=5, column=0, sticky='ew', pady=(5, 10))
        self.total_value = self.label(self.result, 'مدت کل سفر: —', 11, MUTED)
        self.total_value.grid(row=6, column=0, sticky='ew')
        quality = tk.Frame(self.result, bg='#e8f4ef', padx=12, pady=12)
        quality.grid(row=7, column=0, sticky='ew', pady=16)
        quality.columnconfigure(0, weight=1)
        test = self.report['test']
        self.label(quality, 'عملکرد مدل روی داده آزمون', 10, GREEN, True, '#e8f4ef').grid(row=0, column=0, sticky='ew')
        self.label(quality, f"خطای متوسط: {fa(test['mae'], 2)} دقیقه", 11, INK, True, '#e8f4ef').grid(row=1, column=0, sticky='ew', pady=(6, 2))
        self.label(quality, f"ضریب تعیین R²: {fa(test['r2'] * 100, 1)}٪", 10, MUTED, bg='#e8f4ef').grid(row=2, column=0, sticky='ew')
        self.label(quality, f"پیش‌بینی با خطای حداکثر ۵ دقیقه: {fa(test['within_5_min_pct'], 1)}٪", 9, MUTED, bg='#e8f4ef', wraplength=275).grid(row=3, column=0, sticky='ew', pady=(3, 0))
        self.status = self.label(self.result, '', 9, MUTED, wraplength=280)
        self.status.grid(row=8, column=0, sticky='ew')

    def choice(self, key, row, column):
        label, options = LABELS[key]
        self.label(self.form, label, 10, MUTED).grid(row=row, column=column, sticky='ew', padx=6, pady=(4, 1))
        var = tk.StringVar()
        self.variables[key] = var
        ttk.Combobox(self.form, textvariable=var, values=[options[x] for x in CATEGORIES[key]], state='readonly', justify='right', width=15).grid(row=row+1, column=column, sticky='ew', padx=6, pady=(0, 5))

    def entry(self, key, title, row, column):
        self.label(self.form, title, 10, MUTED).grid(row=row, column=column, sticky='ew', padx=6, pady=(4, 1))
        var = tk.StringVar()
        self.variables[key] = var
        ttk.Entry(self.form, textvariable=var, justify='right', font=(FONT, 11), width=12).grid(row=row+1, column=column, sticky='ew', padx=6, pady=(0, 5))

    def build_footer(self):
        footer = tk.Frame(self, bg=BG, padx=23, pady=7)
        footer.grid(row=2, column=0, sticky='ew')
        footer.columnconfigure(1, weight=1)
        self.label(footer, 'نسخه آفلاین ۱٫۰', 9, MUTED, bg=BG).grid(row=0, column=0, sticky='w')
        self.label(footer, 'مدل آموزش‌دیده بر اساس ۱۰٬۰۰۰ سفر | بدون اتصال به موقعیت زنده یا ترافیک آنلاین', 9, MUTED, bg=BG).grid(row=0, column=1, sticky='e')

    def reset(self):
        for key, value in DEFAULTS.items():
            self.variables[key].set(LABELS[key][1][value] if key in LABELS else value)
        self.calculate()

    def calculate(self):
        trip = {}
        try:
            for key, (_, options) in LABELS.items():
                trip[key] = next(k for k, v in options.items() if v == self.variables[key].get())
            trip['trip_distance_km'] = number(self.variables['trip_distance_km'].get())
            count = number(self.variables['estimated_traffic_signals'].get())
            elapsed = number(self.variables['elapsed'].get() or '0')
            if not all(math.isfinite(x) for x in (count, elapsed, trip['trip_distance_km'])):
                raise ValueError
            if not count.is_integer() or count < 0 or trip['trip_distance_km'] <= 0 or elapsed < 0:
                raise ValueError
            trip['estimated_traffic_signals'] = int(count)
            for key in ('is_rush_hour', 'road_construction', 'toll_road'):
                trip[key] = self.variables[key].get()
            prediction = estimate(trip, self.model, elapsed)
        except (ValueError, StopIteration, OverflowError):
            messagebox.showwarning('ورودی نامعتبر', 'مسافت مثبت، تعداد صحیح و نامنفی چراغ‌ها و زمان سپری‌شده نامنفی وارد کنید.', parent=self)
            return
        self.result_value.config(text=fa(prediction['remaining']))
        self.range_value.config(text=f"{fa(prediction['lower'])} تا {fa(prediction['upper'])} دقیقه")
        self.total_value.config(text=f"مدت کل سفر: {fa(prediction['total'])} دقیقه")
        warnings = []
        for key, (low, high) in self.report['ranges'].items():
            if not low <= trip[key] <= high:
                warnings.append('ورودی خارج از محدوده داده‌های آموزشی است؛ برآورد ممکن است کم‌اعتبار باشد.')
                break
        if elapsed > 0:
            warnings.append('زمان باقی‌مانده از تفاضل مدت کل و زمان سپری‌شده برآورد شده است.')
        if elapsed >= prediction['total']:
            warnings.append('مدت پیش‌بینی‌شده سپری شده است؛ برای سفر جاری به اطلاعات تازه مسیر نیاز است.')
        self.status.config(text='\n'.join(warnings) if warnings else 'بازه تخمینی، عدم قطعیت مدل را نشان می‌دهد.')


if __name__ == '__main__':
    App().mainloop()
