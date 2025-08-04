import json
import os
import tkinter as tk
from tkinter import messagebox, scrolledtext, ttk, filedialog, simpledialog
import random
from datetime import datetime
import asyncio
import httpx
import math # Yüzde hesaplamaları için math modülü eklendi

# Windows'ta asyncio event loop policy hatasını çözmek için
try:
    import win32api # Bu satır sadece Windows için geçerlidir, diğer OS'lerde hata verebilir.
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
except (ImportError, AttributeError):
    # win32api bulunamazsa veya WindowsSelectorEventLoopPolicy yoksa, varsayılanı kullan
    pass

# Veri dosyalarının bulunduğu dizin
DATA_DIR = "data"
PAST_SCORES_FILE = os.path.join(DATA_DIR, "past_scores.json")
CURRENT_QUIZ_STATE_FILE = os.path.join(DATA_DIR, "current_quiz_state.json")
TOPICS_DATA_FILE = os.path.join(DATA_DIR, "topics_data.json") # Konu verileri dosyası
IMPORTANT_PEOPLE_FILE = os.path.join(DATA_DIR, "important_people.json") # Önemli insanlar dosyası

# Sabit test dosyalarının bulunduğu dizin
FIXED_TESTS_DIR = "fixed_tests"
TEST1_FILE = os.path.join(FIXED_TESTS_DIR, "test1.json") # Test 1 soruları dosyası

# Global değişken: Admin oturumu açık mı?
admin_logged_in = False

# Gemini API anahtarı (Canvas ortamında otomatik sağlanır)
API_KEY = "" # Bu kısım Canvas tarafından otomatik doldurulacaktır.

# Tüm kategori, zorluk ve konu dosyalarını ve içeriklerini yükler
def load_all_questions():
    print("DEBUG: Tüm sorular yükleniyor...")
    all_questions = {}
    categories = ["tarih", "cografya", "vatandaslik", "genelkultur"]
    all_known_difficulties = ["kolay", "orta", "zor", "ösym sordu"]

    for category in categories:
        file_path = os.path.join(DATA_DIR, f"{category}_sorulari.json")
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                if category not in all_questions:
                    all_questions[category] = {}

                for diff in all_known_difficulties:
                    if diff not in data[category]:
                        data[category][diff] = []
                    processed_questions = []
                    for q in data[category][diff]:
                        q['category'] = q.get('category', category)
                        q['difficulty'] = q.get('difficulty', diff)
                        q['topic'] = q.get('topic', 'Genel') # Varsayılan konu
                        # Yeni alanları ekle, yoksa boş string varsayılan olarak ata
                        q['wrong_answer_explanation'] = q.get('wrong_answer_explanation', '')
                        q['hint'] = q.get('hint', '')
                        processed_questions.append(q)
                    all_questions[category][diff] = processed_questions
                    print(f"DEBUG:   Yüklenen: Kategori='{category}', Zorluk='{diff}', Soru Sayısı: {len(all_questions[category][diff])}")


        except FileNotFoundError:
            messagebox.showwarning("Uyarı", f"{file_path} bulunamadı. Yeni bir dosya oluşturulacak.")
            all_questions[category] = {diff: [] for diff in all_known_difficulties}
            print(f"DEBUG:   '{file_path}' bulunamadığı için boş olarak başlatıldı.")
        except json.JSONDecodeError:
            messagebox.showerror("Hata", f"{file_path} bozuk veya geçersiz JSON formatında. Dosya sıfırlanacak.")
            all_questions[category] = {diff: [] for diff in all_known_difficulties}
            print(f"ERROR:   '{file_path}' bozuk olduğu için sıfırlandı.")
    print("DEBUG: Tüm sorular yükleme tamamlandı.")
    return all_questions

# Tüm soruları JSON dosyalarına kaydeder
def save_all_questions(questions_data):
    print("DEBUG: Tüm sorular kaydediliyor...")
    for category, difficulties in questions_data.items():
        file_path = os.path.join(DATA_DIR, f"{category}_sorulari.json")
        try:
            data_to_save = {category: difficulties}
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(data_to_save, f, ensure_ascii=False, indent=4)
            print(f"DEBUG: {file_path} başarıyla kaydedildi.")
        except IOError as e:
            messagebox.showerror("Hata", f"Sorular kaydedilirken bir hata oluştu: {e}")
            print(f"ERROR: Sorular kaydedilirken bir hata oluştu: {e}")
    print("DEBUG: Tüm sorular kaydedildi.")

# Geçmiş sınav sonuçlarını yükler
def load_past_scores():
    print("DEBUG: Geçmiş skorlar yükleniyor...")
    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR)
    if not os.path.exists(PAST_SCORES_FILE):
        with open(PAST_SCORES_FILE, 'w', encoding='utf-8') as f:
            json.dump([], f, ensure_ascii=False, indent=4)
    try:
        with open(PAST_SCORES_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
            print("DEBUG: Geçmiş skorlar yüklendi.")
            return data
    except json.JSONDecodeError:
        messagebox.showerror("Hata", "Geçmiş skorlar dosyası bozuk. Sıfırlanacak.")
        print("ERROR: Geçmiş skorlar dosyası bozuk. Sıfırlanacak.")
        return []
    except FileNotFoundError:
        print("DEBUG: Geçmiş skorlar dosyası bulunamadı, boş liste döndürüldü.")
        return []

# Geçmiş sınav sonucunu kaydeder
def save_past_score(score_entry):
    print("DEBUG: Geçmiş skor kaydediliyor...")
    past_scores = load_past_scores()
    past_scores.append(score_entry)
    try:
        with open(PAST_SCORES_FILE, 'w', encoding='utf-8') as f:
            json.dump(past_scores, f, ensure_ascii=False, indent=4)
        print("DEBUG: Geçmiş skor başarıyla kaydedildi.")
    except IOError as e:
        messagebox.showerror("Hata", f"Skor kaydedilirken bir hata oluştu: {e}")
        print(f"ERROR: Skor kaydedilirken bir hata oluştu: {e}")

# Mevcut sınav durumunu kaydeder
def save_current_quiz_state(state):
    print("DEBUG: Mevcut sınav durumu kaydediliyor...")
    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR)
    try:
        with open(CURRENT_QUIZ_STATE_FILE, 'w', encoding='utf-8') as f:
            json.dump(state, f, ensure_ascii=False, indent=4)
        print("DEBUG: Mevcut sınav durumu başarıyla kaydedildi.")
    except IOError as e:
        messagebox.showerror("Hata", f"Sınav durumu kaydedilirken bir hata oluştu: {e}")
        print(f"ERROR: Sınav durumu kaydedilirken bir hata oluştu: {e}")

# Mevcut sınav durumunu yükler
def load_current_quiz_state():
    print("DEBUG: Mevcut sınav durumu yükleniyor...")
    if os.path.exists(CURRENT_QUIZ_STATE_FILE):
        try:
            with open(CURRENT_QUIZ_STATE_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
                print("DEBUG: Mevcut sınav durumu yüklendi.")
                return data
        except json.JSONDecodeError:
            messagebox.showerror("Hata", "Sınav durumu dosyası bozuk. Sıfırlanacak.")
            print("ERROR: Sınav durumu dosyası bozuk. Sıfırlanacak.")
            return None
    print("DEBUG: Mevcut sınav durumu dosyası bulunamadı, None döndürüldü.")
    return None

# Mevcut sınav durumunu siler
def clear_current_quiz_state():
    print("DEBUG: Mevcut sınav durumu siliniyor...")
    if os.path.exists(CURRENT_QUIZ_STATE_FILE):
        os.remove(CURRENT_QUIZ_STATE_FILE)
        print("DEBUG: Mevcut sınav durumu dosyası silindi.")

# Konu verilerini yükler
def load_topics_data():
    print("DEBUG: Konu verileri yükleniyor...")
    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR)
    if not os.path.exists(TOPICS_DATA_FILE):
        with open(TOPICS_DATA_FILE, 'w', encoding='utf-8') as f:
            json.dump({}, f, ensure_ascii=False, indent=4)
        print("DEBUG: topics_data.json dosyası bulunamadı, boş olarak oluşturuldu.")
    try:
        with open(TOPICS_DATA_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
            print("DEBUG: Konu verileri başarıyla yüklendi.")
            return data
    except json.JSONDecodeError:
        messagebox.showerror("Hata", "Konu verileri dosyası bozuk. Sıfırlanacak.")
        print("ERROR: Konu verileri dosyası bozuk. Sıfırlanacak.")
        return {}
    except FileNotFoundError: 
        print("DEBUG: topics_data.json dosyası bulunamadı (ikinci kontrol), boş liste döndürüldü.")
        return {}

# Konu verilerini kaydeder
def save_topics_data(topics_data):
    print("DEBUG: Konu verileri kaydediliyor...")
    try:
        with open(TOPICS_DATA_FILE, 'w', encoding='utf-8') as f:
            json.dump(topics_data, f, ensure_ascii=False, indent=4)
        print("DEBUG: Konu verileri başarıyla kaydedildi.")
    except IOError as e:
        messagebox.showerror("Hata", f"Konu verileri kaydedilirken bir hata oluştu: {e}")
        print(f"ERROR: Konu verileri kaydedilirken bir hata oluştu: {e}")
    except Exception as e:
        messagebox.showerror("Hata", f"Beklenmeyen bir hata oluştu: {e}")
        print(f"ERROR: Beklenmeyen bir hata oluştu: {e}")

# YENİ: Önemli İnsanlar verilerini yükler
def load_important_people():
    print("DEBUG: Önemli İnsanlar verileri yükleniyor...")
    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR)
    if not os.path.exists(IMPORTANT_PEOPLE_FILE):
        with open(IMPORTANT_PEOPLE_FILE, 'w', encoding='utf-8') as f:
            json.dump([], f, ensure_ascii=False, indent=4)
        print("DEBUG: important_people.json dosyası bulunamadı, boş olarak oluşturuldu.")
    try:
        with open(IMPORTANT_PEOPLE_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)
            print("DEBUG: Önemli İnsanlar verileri başarıyla yüklendi.")
            return data
    except json.JSONDecodeError:
        messagebox.showerror("Hata", "Önemli İnsanlar dosyası bozuk. Sıfırlanacak.")
        print("ERROR: Önemli İnsanlar dosyası bozuk. Sıfırlanacak.")
        return []
    except FileNotFoundError:
        print("DEBUG: important_people.json dosyası bulunamadı (ikinci kontrol), boş liste döndürüldü.")
        return []

# YENİ: Önemli İnsanlar verilerini kaydeder
def save_important_people(people_data):
    print("DEBUG: Önemli İnsanlar verileri kaydediliyor...")
    try:
        with open(IMPORTANT_PEOPLE_FILE, 'w', encoding='utf-8') as f:
            json.dump(people_data, f, ensure_ascii=False, indent=4)
        print("DEBUG: Önemli İnsanlar verileri başarıyla kaydedildi.")
    except IOError as e:
        messagebox.showerror("Hata", f"Önemli İnsanlar verileri kaydedilirken bir hata oluştu: {e}")
        print(f"ERROR: Önemli İnsanlar verileri kaydedilirken bir hata oluştu: {e}")
    except Exception as e:
        messagebox.showerror("Hata", f"Beklenmeyen bir hata oluştu: {e}")
        print(f"ERROR: Beklenmeyen bir hata oluştu: {e}")


# Sabit test sorularını yükler (örn: Test 1)
def load_test_questions(file_path):
    print(f"DEBUG: Test soruları yükleniyor: {file_path}...")
    if not os.path.exists(FIXED_TESTS_DIR):
        os.makedirs(FIXED_TESTS_DIR)
        print(f"DEBUG: '{FIXED_TESTS_DIR}' dizini oluşturuldu.")
    
    if not os.path.exists(file_path):
        messagebox.showwarning("Uyarı", f"'{os.path.basename(file_path)}' bulunamadı. Lütfen 'fixed_tests' klasörüne yerleştirin.")
        print(f"WARNING: '{file_path}' bulunamadı.")
        return []
    
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            print(f"DEBUG: '{file_path}' başarıyla yüklendi. Soru sayısı: {len(data)}")
            return data
    except json.JSONDecodeError:
        messagebox.showerror("Hata", f"'{os.path.basename(file_path)}' dosyası bozuk veya geçersiz JSON formatında. Lütfen kontrol edin.")
        print(f"ERROR: '{file_path}' bozuk veya geçersiz JSON formatında.")
        return []
    except Exception as e:
        messagebox.showerror("Hata", f"Test soruları yüklenirken bir hata oluştu: {e}")
        print(f"ERROR: Test soruları yüklenirken bir hata oluştu: {e}")
        return []


class QuizApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("KPSS Soru Bankası")
        self.geometry("1200x800")
        self.configure(bg="#f0f2f5") 

        # Stil ayarları
        self.style = ttk.Style(self)
        self.style.theme_use('clam') 
        self.style.configure("TFrame", background="#f0f2f5")
        self.style.configure("TLabel", background="#f0f2f5", font=("Arial", 12))
        self.style.configure("TButton", font=("Arial", 12, "bold"), padding=10, relief="flat", background="#4CAF50", foreground="white")
        self.style.map("TButton", background=[('active', '#45a049')])
        self.style.configure("Treeview", font=("Arial", 10), rowheight=25, background="#ffffff", fieldbackground="#ffffff")
        self.style.configure("Treeview.Heading", font=("Arial", 11, "bold"), background="#d3d3d3", foreground="#333")
        self.style.map("Treeview.Heading", background=[('active', '#c0c0c0')])
        self.style.map("Treeview", background=[('selected', '#a8d1ff')]) 

        self.all_questions = load_all_questions()
        self.past_scores = load_past_scores()
        self.topics_data = load_topics_data() 
        self.important_people = load_important_people() # YENİ: Önemli İnsanlar verilerini yükle
        self.test1_questions = load_test_questions(TEST1_FILE) 
        self.current_quiz_state = None

        self.frames = {}
        self.create_main_menu_frame()
        self.create_quiz_settings_frame()
        self.create_quiz_frame()
        self.create_past_scores_tab()
        self.create_admin_panel()
        self.create_admin_login_frame() 
        self.create_topics_frame()
        self.create_exams_frame() 
        self.create_important_people_frame() # YENİ: Önemli İnsanlar çerçevesini oluştur

        self.show_frame(self.main_menu_frame)

        # Uygulama kapatılırken mevcut sınav durumunu kaydet
        self.protocol("WM_DELETE_WINDOW", self.on_closing)

        # Asyncio olay döngüsünü Tkinter ile entegre etmek için
        self.loop = asyncio.get_event_loop()
        self.after(100, self._run_async_tasks)

    def _run_async_tasks(self):
        # Asyncio olay döngüsünü küçük adımlarla çalıştır
        self.loop.call_soon(self.loop.stop)
        self.loop.run_forever()
        self.after(100, self._run_async_tasks)

    def on_closing(self):
        if hasattr(self, 'current_quiz_state') and self.current_quiz_state:
            if messagebox.askyesno("Sınavı Kaydet", "Devam eden bir sınav var. Çıkmadan önce kaydetmek ister misiniz?"):
                save_current_quiz_state(self.current_quiz_state)
                messagebox.showinfo("Kaydedildi", "Sınav durumu kaydedildi.")
            else:
                clear_current_quiz_state()
        self.destroy()

    def show_frame(self, frame):
        for f in self.frames.values():
            f.pack_forget()
        frame.pack(fill="both", expand=True)

    def create_main_menu_frame(self):
        self.main_menu_frame = ttk.Frame(self)
        self.frames["main_menu"] = self.main_menu_frame

        tk.Label(self.main_menu_frame, text="KPSS Soru Bankası", font=("Arial", 28, "bold"), bg="#f0f2f5", fg="#333").pack(pady=50)

        ttk.Button(self.main_menu_frame, text="Yeni Sınav Başlat", command=lambda: self.show_frame(self.quiz_settings_frame)).pack(pady=15, ipadx=20, ipady=10)
        ttk.Button(self.main_menu_frame, text="Denemeler", command=lambda: self.show_frame(self.exams_frame)).pack(pady=15, ipadx=20, ipady=10) 
        ttk.Button(self.main_menu_frame, text="Kaldığın Yerden Devam Et", command=self.continue_quiz).pack(pady=15, ipadx=20, ipady=10)
        ttk.Button(self.main_menu_frame, text="Geçmiş Netler", command=lambda: [self.populate_past_scores_tab(), self.show_frame(self.past_scores_frame)]).pack(pady=15, ipadx=20, ipady=10)
        ttk.Button(self.main_menu_frame, text="Konularım", command=lambda: [self.populate_topics_tree(), self.show_frame(self.topics_frame)]).pack(pady=15, ipadx=20, ipady=10)
        ttk.Button(self.main_menu_frame, text="Önemli İnsanlar", command=lambda: [self.populate_important_people_tree(), self.show_frame(self.important_people_frame)]).pack(pady=15, ipadx=20, ipady=10) # YENİ: Önemli İnsanlar butonu
        ttk.Button(self.main_menu_frame, text="Yönetim Paneli", command=self.admin_login_direct).pack(pady=15, ipadx=20, ipady=10) 
        ttk.Button(self.main_menu_frame, text="Çıkış", command=self.on_closing).pack(pady=15, ipadx=20, ipady=10)

    def create_exams_frame(self):
        self.exams_frame = ttk.Frame(self)
        self.frames["exams"] = self.exams_frame

        tk.Label(self.exams_frame, text="Denemeler", font=("Arial", 28, "bold"), bg="#f0f2f5", fg="#333").pack(pady=50)

        ttk.Button(self.exams_frame, text="Genel Deneme (Test 1)", command=self.start_general_exam).pack(pady=15, ipadx=20, ipady=10)
        
        ttk.Button(self.exams_frame, text="Özel Deneme Oluştur", command=self.start_custom_trial_exam).pack(pady=15, ipadx=20, ipady=10)

        ttk.Button(self.exams_frame, text="Ana Menüye Dön", command=lambda: self.show_frame(self.main_menu_frame)).pack(pady=30, ipadx=20, ipady=10)


    def create_quiz_settings_frame(self):
        self.quiz_settings_frame = ttk.Frame(self)
        self.frames["quiz_settings"] = self.quiz_settings_frame

        tk.Label(self.quiz_settings_frame, text="Sınav Ayarları", font=("Arial", 24, "bold"), bg="#f0f2f5", fg="#333").pack(pady=40)

        # Kategori Seçimi
        category_frame = ttk.Frame(self.quiz_settings_frame)
        category_frame.pack(pady=10)
        tk.Label(category_frame, text="Kategori Seç:", font=("Arial", 14), bg="#f0f2f5").pack(side="left", padx=10)
        self.category_var = tk.StringVar(self)
        self.category_var.set("tarih") 
        categories = ["tarih", "cografya", "vatandaslik", "genelkultur"]
        category_options = ttk.OptionMenu(category_frame, self.category_var, self.category_var.get(), *categories)
        category_options.pack(side="left", ipadx=5, ipady=5)

        # Zorluk Seviyesi Seçimi
        difficulty_frame = ttk.Frame(self.quiz_settings_frame)
        difficulty_frame.pack(pady=10)
        tk.Label(difficulty_frame, text="Zorluk Seviyesi:", font=("Arial", 14), bg="#f0f2f5").pack(side="left", padx=10)
        self.difficulty_var = tk.StringVar(self)
        self.difficulty_var.set("orta") 
        difficulties = ["kolay", "orta", "zor", "ösym sordu", "rastgele"] 
        difficulty_options = ttk.OptionMenu(difficulty_frame, self.difficulty_var, self.difficulty_var.get(), *difficulties)
        difficulty_options.pack(side="left", ipadx=5, ipady=5)

        # Konu Seçimi (Sınav Ayarları için)
        topic_frame = ttk.Frame(self.quiz_settings_frame)
        topic_frame.pack(pady=10)
        tk.Label(topic_frame, text="Konu Seç (İsteğe Bağlı):", font=("Arial", 14), bg="#f0f2f5").pack(side="left", padx=10)
        self.quiz_topic_var = tk.StringVar(self)
        self.quiz_topic_var.set("Tümü") 
        self.quiz_topic_options_menu = ttk.OptionMenu(topic_frame, self.quiz_topic_var, self.quiz_topic_var.get(), "Tümü")
        self.quiz_topic_options_menu.pack(side="left", ipadx=5, ipady=5)
        self.category_var.trace_add("write", self.update_quiz_topics_options)
        self.difficulty_var.trace_add("write", self.update_quiz_topics_options)
        self.update_quiz_topics_options()

        # Soru Sayısı
        num_questions_frame = ttk.Frame(self.quiz_settings_frame)
        num_questions_frame.pack(pady=10)
        tk.Label(num_questions_frame, text="Soru Sayısı:", font=("Arial", 14), bg="#f0f2f5").pack(side="left", padx=10)
        self.num_questions_var = tk.StringVar(self)
        self.num_questions_var.set("10") 
        num_questions_entry = ttk.Entry(num_questions_frame, textvariable=self.num_questions_var, width=5, font=("Arial", 14))
        num_questions_entry.pack(side="left", ipadx=5, ipady=5)

        # Sınav Türü Seçimi (Normal Sınav / Hatalarım)
        quiz_type_frame = ttk.Frame(self.quiz_settings_frame)
        quiz_type_frame.pack(pady=10)
        tk.Label(quiz_type_frame, text="Sınav Türü:", font=("Arial", 14), bg="#f0f2f5").pack(side="left", padx=10)
        self.quiz_type_var = tk.StringVar(self)
        self.quiz_type_var.set("normal") 
        ttk.Radiobutton(quiz_type_frame, text="Normal Sınav", variable=self.quiz_type_var, value="normal", command=self.toggle_quiz_type_settings).pack(side="left", padx=5)
        ttk.Radiobutton(quiz_type_frame, text="Hatalarım", variable=self.quiz_type_var, value="mistakes", command=self.toggle_quiz_type_settings).pack(side="left", padx=5)

        # Hatalarım için ayarlar (başlangıçta gizli)
        self.mistakes_settings_frame = ttk.Frame(self.quiz_settings_frame)

        tk.Label(self.mistakes_settings_frame, text="Yanlış Cevaplanan Konu:", font=("Arial", 14), bg="#f0f2f5").pack(side="left", padx=10)
        self.mistakes_category_var = tk.StringVar(self)
        self.mistakes_category_var.set("tümü") 
        categories = ["tümü"] + ["tarih", "cografya", "vatandaslik", "genelkultur"]
        self.mistakes_category_options = ttk.OptionMenu(self.mistakes_settings_frame, self.mistakes_category_var, self.mistakes_category_var.get(), *categories)
        self.mistakes_category_options.pack(side="left", ipadx=5, ipady=5)

        tk.Label(self.mistakes_settings_frame, text="Yanlış Cevaplanan Konu Detayı:", font=("Arial", 14), bg="#f0f2f5").pack(side="left", padx=10)
        self.mistakes_topic_var = tk.StringVar(self)
        self.mistakes_topic_var.set("Tümü") 
        self.mistakes_topic_options_menu = ttk.OptionMenu(self.mistakes_settings_frame, self.mistakes_topic_var, self.mistakes_topic_var.get(), "Tümü")
        self.mistakes_topic_options_menu.pack(side="left", ipadx=5, ipady=5)
        self.mistakes_category_var.trace_add("write", self.update_mistakes_topics_options)
        self.update_mistakes_topics_options()

        # Başlat Butonu
        ttk.Button(self.quiz_settings_frame, text="Sınavı Başlat", command=self.start_quiz).pack(pady=30, ipadx=30, ipady=15)
        ttk.Button(self.quiz_settings_frame, text="Ana Menüye Dön", command=lambda: self.show_frame(self.main_menu_frame)).pack(pady=10, ipadx=20, ipady=10)

        self.toggle_quiz_type_settings()

    def update_quiz_topics_options(self, *args):
        category = self.category_var.get()
        topics = set()

        if category in self.all_questions:
            for diff_key in self.all_questions[category]:
                for q in self.all_questions[category][diff_key]:
                    topics.add(q.get('topic', 'Genel'))
        
        menu = self.quiz_topic_options_menu["menu"]
        menu.delete(0, "end")
        
        self.quiz_topic_var.set("Tümü")
        menu.add_command(label="Tümü", command=tk._setit(self.quiz_topic_var, "Tümü"))
        for topic in sorted(list(topics)):
            menu.add_command(label=topic, command=tk._setit(self.quiz_topic_var, topic))

    def update_mistakes_topics_options(self, *args):
        selected_category = self.mistakes_category_var.get()
        topics = set()
        
        self.past_scores = load_past_scores() 

        for score_entry in self.past_scores:
            if 'wrong_answers_details' in score_entry:
                for q_detail in score_entry['wrong_answers_details']:
                    category_match = (selected_category == "tümü" or q_detail.get('category') == selected_category)
                    
                    if category_match: 
                        topics.add(q_detail.get('topic', 'Genel'))
        
        menu = self.mistakes_topic_options_menu["menu"]
        menu.delete(0, "end")

        self.mistakes_topic_var.set("Tümü")
        menu.add_command(label="Tümü", command=tk._setit(self.mistakes_topic_var, "Tümü"))
        for topic in sorted(list(topics)):
            menu.add_command(label=topic, command=tk._setit(self.mistakes_topic_var, topic))


    def toggle_quiz_type_settings(self):
        if self.quiz_type_var.get() == "mistakes":
            self.mistakes_settings_frame.pack(pady=10)
            self.update_mistakes_topics_options() 
        else:
            self.mistakes_settings_frame.pack_forget()

    def start_quiz(self):
        quiz_type = self.quiz_type_var.get()
        category = self.category_var.get()
        difficulty = self.difficulty_var.get()
        topic = self.quiz_topic_var.get()
        num_questions_str = self.num_questions_var.get()
        mistakes_category = self.mistakes_category_var.get()
        mistakes_topic = self.mistakes_topic_var.get()

        try:
            num_questions = int(num_questions_str)
            if num_questions <= 0:
                messagebox.showerror("Hata", "Soru sayısı pozitif bir tam sayı olmalıdır.")
                return
        except ValueError:
            messagebox.showerror("Hata", "Soru sayısı geçersiz. Lütfen bir sayı girin.")
            return

        if quiz_type == "normal":
            self.start_normal_quiz(category, difficulty, topic, num_questions)
        elif quiz_type == "mistakes":
            self.start_mistakes_practice_quiz(mistakes_category, mistakes_topic, num_questions)

    def start_normal_quiz(self, category, difficulty, topic, num_questions):
        available_questions = []
        if difficulty == "rastgele":
            if category in self.all_questions:
                for diff_key in self.all_questions[category]:
                    for q in self.all_questions[category][diff_key]:
                        available_questions.append(q)
        else:
            available_questions = self.all_questions.get(category, {}).get(difficulty, [])

        if topic != "Tümü":
            available_questions = [q for q in available_questions if q.get('topic') == topic]

        if not available_questions:
            messagebox.showwarning("Uyarı", f"Seçilen kategori ({category}), zorluk seviyesi ({difficulty}) ve konu ({topic}) için soru bulunamadı.")
            return

        if len(available_questions) < num_questions:
            messagebox.showwarning("Uyarı", f"Seçilen kriterlere uygun yeterli soru yok. Mevcut soru sayısı: {len(available_questions)}")
            num_questions = len(available_questions)

        self.quiz_questions = random.sample(available_questions, num_questions)
        self.current_question_index = 0
        self.user_answers = [""] * num_questions
        self.correct_answers_count = 0
        self.wrong_answers_count = 0
        self.unanswered_count = 0 # YENİ: Boş bırakılan sorular için sayıcı
        self.quiz_start_time = datetime.now()
        self.quiz_category = category
        self.quiz_difficulty = difficulty
        self.quiz_topic = topic
        self.quiz_type = "Normal Sınav"
        self.wrong_questions_details = []

        self.current_quiz_state = {
            "quiz_questions": self.quiz_questions,
            "current_question_index": self.current_question_index,
            "user_answers": self.user_answers,
            "correct_answers_count": self.correct_answers_count,
            "wrong_answers_count": self.wrong_answers_count,
            "unanswered_count": self.unanswered_count, # YENİ: Duruma ekle
            "quiz_start_time": self.quiz_start_time.isoformat(),
            "quiz_category": self.quiz_category,
            "quiz_difficulty": self.quiz_difficulty,
            "quiz_topic": self.quiz_topic,
            "quiz_type": self.quiz_type,
            "wrong_questions_details": self.wrong_questions_details
        }
        self.load_question()
        self.show_frame(self.quiz_frame)

    def start_general_exam(self):
        """Önceden belirlenmiş 60 soruluk genel deneme sınavını başlatır."""
        print("DEBUG: Genel Deneme (Test 1) başlatılıyor...")
        if not self.test1_questions:
            messagebox.showwarning("Uyarı", "Test 1 soruları bulunamadı veya yüklenemedi. Lütfen 'fixed_tests/test1.json' dosyasını kontrol edin.")
            print("WARNING: Test 1 soruları boş.")
            return

        self.quiz_questions = list(self.test1_questions) 
        random.shuffle(self.quiz_questions) 

        self.current_question_index = 0
        self.user_answers = [""] * len(self.quiz_questions)
        self.correct_answers_count = 0
        self.wrong_answers_count = 0
        self.unanswered_count = 0 # YENİ: Boş bırakılan sorular için sayıcı
        self.quiz_start_time = datetime.now()
        self.quiz_category = "Genel" 
        self.quiz_difficulty = "Test 1" 
        self.quiz_topic = "Karma" 
        self.quiz_type = "Genel Deneme - Test 1"
        self.wrong_questions_details = []

        self.current_quiz_state = {
            "quiz_questions": self.quiz_questions,
            "current_question_index": self.current_question_index,
            "user_answers": self.user_answers,
            "correct_answers_count": self.correct_answers_count,
            "wrong_answers_count": self.wrong_answers_count,
            "unanswered_count": self.unanswered_count, # YENİ: Duruma ekle
            "quiz_start_time": self.quiz_start_time.isoformat(),
            "quiz_category": self.quiz_category,
            "quiz_difficulty": self.quiz_difficulty,
            "quiz_topic": self.quiz_topic,
            "quiz_type": self.quiz_type,
            "wrong_questions_details": self.wrong_questions_details
        }
        self.load_question()
        self.show_frame(self.quiz_frame)
        print("DEBUG: Genel Deneme (Test 1) başarıyla başlatıldı.")

    # Belirtilen kurallara göre özel deneme sınavı oluşturan ve başlatan fonksiyon
    def start_custom_trial_exam(self):
        print("DEBUG: Özel Deneme Sınavı oluşturuluyor...")
        
        # Hedef soru sayıları ve kategori sıralaması
        # Bu dictionary'nin sırası önemli olacak
        exam_structure_and_order = [
            ('tarih', 27),
            ('cografya', 18),
            ('vatandaslik', 9),
            ('genelkultur', 6)
        ]
        
        # Zorluk dağılım yüzdeleri
        difficulty_distribution = {
            'kolay': 0.15,
            'orta': 0.35,
            'zor': 0.30,
            'ösym sordu': 0.20
        }

        final_exam_questions = []
        warnings = []

        for category, total_needed_for_category in exam_structure_and_order: # Iterate through the ordered list
            print(f"DEBUG: Kategori '{category}' için {total_needed_for_category} soru seçiliyor...")
            
            category_questions = []
            
            # Her zorluk seviyesi için hedeflenen soru sayısını hesapla
            needed_counts_per_difficulty = {}
            remaining_for_category_adjustment = total_needed_for_category

            # Yüzdelere göre başlangıçta dağıtımı yap
            for difficulty, percentage in difficulty_distribution.items():
                count = round(total_needed_for_category * percentage)
                needed_counts_per_difficulty[difficulty] = count
                remaining_for_category_adjustment -= count
            
            # Kalan soruları (yuvarlama farkından dolayı) en büyük zorluktan başlayarak dağıt
            sorted_difficulties = sorted(difficulty_distribution.keys(), key=lambda x: difficulty_distribution[x], reverse=True)
            for difficulty in sorted_difficulties:
                if remaining_for_category_adjustment > 0:
                    needed_counts_per_difficulty[difficulty] += 1
                    remaining_for_category_adjustment -= 1
                elif remaining_for_category_adjustment < 0 and needed_counts_per_difficulty[difficulty] > 0:
                    needed_counts_per_difficulty[difficulty] -= 1
                    remaining_for_category_adjustment += 1

            print(f"DEBUG: Kategori '{category}' için zorluk dağılımı (hedeflenen): {needed_counts_per_difficulty}")

            for difficulty, count_needed in needed_counts_per_difficulty.items():
                if count_needed <= 0: 
                    continue

                available_questions_in_difficulty = self.all_questions.get(category, {}).get(difficulty, [])
                print(f"DEBUG:   '{category.capitalize()}' - '{difficulty.capitalize()}' için mevcut soru: {len(available_questions_in_difficulty)}, istenen: {count_needed}")
                
                if len(available_questions_in_difficulty) < count_needed:
                    warning_msg = (
                        f"'{category.capitalize()}' kategorisi '{difficulty}' zorluğunda yeterli soru yok. "
                        f"Gereken: {count_needed}, Mevcut: {len(available_questions_in_difficulty)}. "
                        f"Mevcut olan {len(available_questions_in_difficulty)} soru eklenecek."
                    )
                    warnings.append(warning_msg)
                    print(f"WARNING: {warning_msg}")
                    # Shuffle within the available questions for this difficulty before extending
                    random.shuffle(available_questions_in_difficulty)
                    category_questions.extend(available_questions_in_difficulty) 
                else:
                    # Shuffle within the available questions for this difficulty before sampling
                    # This ensures randomness for questions chosen within the difficulty, while respecting overall category order.
                    random.shuffle(available_questions_in_difficulty)
                    selected = random.sample(available_questions_in_difficulty, count_needed)
                    category_questions.extend(selected)
            
            # Tarih sorularını kronolojik sırala (konu adına göre alfabetik)
            if category == 'tarih':
                # Eğer konuların kronolojik bir sırası yoksa, alfabetik sıralama yapılır.
                # Gerçek kronolojik sıralama için 'topic' alanına bir tarih veya sıra numarası eklenmesi gerekir.
                category_questions.sort(key=lambda x: x.get('topic', '')) 
                print(f"DEBUG: Tarih soruları kronolojik (konu adına göre alfabetik) olarak sıralandı.")
            
            # Add the prepared category questions to the final list in order
            final_exam_questions.extend(category_questions)

        if warnings:
            messagebox.showwarning("Yetersiz Soru Uyarısı", "\n".join(warnings))

        if not final_exam_questions:
            messagebox.showerror("Hata", "Deneme oluşturulamadı. Veritabanında hiç soru bulunmuyor veya seçilen kriterlere uygun soru yok.")
            return

        # random.shuffle(final_exam_questions) # Bu satır kaldırıldı, çünkü kategori sıralaması bozulmamalı.

        self.quiz_questions = final_exam_questions
        self.current_question_index = 0
        self.user_answers = [""] * len(self.quiz_questions)
        self.correct_answers_count = 0
        self.wrong_answers_count = 0
        self.unanswered_count = 0 # YENİ: Boş bırakılan sorular için sayıcı
        self.quiz_start_time = datetime.now()
        self.quiz_category = "Karma"
        self.quiz_difficulty = "Özel Deneme"
        self.quiz_topic = "Karma"
        self.quiz_type = "Özel Deneme"
        self.wrong_questions_details = []

        self.current_quiz_state = {
            "quiz_questions": self.quiz_questions,
            "current_question_index": self.current_question_index,
            "user_answers": self.user_answers,
            "correct_answers_count": self.correct_answers_count,
            "wrong_answers_count": self.wrong_answers_count,
            "unanswered_count": self.unanswered_count, # YENİ: Duruma ekle
            "quiz_start_time": self.quiz_start_time.isoformat(),
            "quiz_category": self.quiz_category,
            "quiz_difficulty": self.quiz_difficulty,
            "quiz_topic": self.quiz_topic,
            "quiz_type": self.quiz_type,
            "wrong_questions_details": self.wrong_questions_details
        }
        self.load_question()
        self.show_frame(self.quiz_frame)
        print(f"DEBUG: Özel Deneme Sınavı {len(self.quiz_questions)} soru ile başarıyla başlatıldı.")


    def start_mistakes_practice_quiz(self, mistakes_category, mistakes_topic, num_questions):
        all_wrong_questions = []
        for score_entry in self.past_scores:
            if 'wrong_answers_details' in score_entry:
                for q_detail in score_entry['wrong_answers_details']:
                    category_match = (mistakes_category == "tümü" or q_detail.get('category') == mistakes_category)
                    topic_match = (mistakes_topic == "Tümü" or q_detail.get('topic', 'Genel') == mistakes_topic)
                    if category_match and topic_match:
                        all_wrong_questions.append(q_detail)

        if not all_wrong_questions:
            messagebox.showwarning("Uyarı", f"Seçilen kriterlere uygun yanlış cevaplanan soru bulunamadı.")
            return

        if len(all_wrong_questions) < num_questions:
            messagebox.showwarning("Uyarı", f"Seçilen kriterlere uygun yeterli yanlış soru yok. Mevcut yanlış soru sayısı: {len(all_wrong_questions)}")
            num_questions = len(all_wrong_questions)

        self.quiz_questions = random.sample(all_wrong_questions, num_questions)
        self.current_question_index = 0
        self.user_answers = [""] * num_questions
        self.correct_answers_count = 0
        self.wrong_answers_count = 0
        self.unanswered_count = 0 # YENİ: Boş bırakılan sorular için sayıcı
        self.quiz_start_time = datetime.now()
        self.quiz_category = mistakes_category
        self.quiz_difficulty = "Hatalarım"
        self.quiz_topic = mistakes_topic
        self.quiz_type = "Hatalarım"
        self.wrong_questions_details = []

        self.current_quiz_state = {
            "quiz_questions": self.quiz_questions,
            "current_question_index": self.current_question_index,
            "user_answers": self.user_answers,
            "correct_answers_count": self.correct_answers_count,
            "wrong_answers_count": self.wrong_answers_count,
            "unanswered_count": self.unanswered_count, # YENİ: Duruma ekle
            "quiz_start_time": self.quiz_start_time.isoformat(),
            "quiz_category": self.quiz_category,
            "quiz_difficulty": self.quiz_difficulty,
            "quiz_topic": self.quiz_topic,
            "quiz_type": self.quiz_type,
            "wrong_questions_details": self.wrong_questions_details
        }
        self.load_question()
        self.show_frame(self.quiz_frame)

    def continue_quiz(self):
        state = load_current_quiz_state()
        if state:
            self.quiz_questions = state["quiz_questions"]
            self.current_question_index = state["current_question_index"]
            self.user_answers = state["user_answers"]
            self.correct_answers_count = state["correct_answers_count"]
            self.wrong_answers_count = state["wrong_answers_count"]
            self.unanswered_count = state.get("unanswered_count", 0) # YENİ: Yüklerken boş bırakılanları da al
            self.quiz_start_time = datetime.fromisoformat(state["quiz_start_time"])
            self.quiz_category = state["quiz_category"]
            self.quiz_difficulty = state["quiz_difficulty"]
            self.quiz_topic = state.get("quiz_topic", "Genel")
            self.quiz_type = state["quiz_type"]
            self.wrong_questions_details = state.get("wrong_questions_details", [])

            self.current_quiz_state = state

            self.load_question()
            self.show_frame(self.quiz_frame)
            messagebox.showinfo("Devam Ediliyor", "Kaydedilen sınavdan devam ediliyor.")
        else:
            messagebox.showinfo("Bilgi", "Devam eden bir sınav bulunamadı.")

    def create_quiz_frame(self):
        self.quiz_frame = ttk.Frame(self)
        self.frames["quiz"] = self.quiz_frame

        self.question_text = scrolledtext.ScrolledText(self.quiz_frame, wrap=tk.WORD, font=("Arial", 16), height=10, state="disabled", bg="#e0e6ed", fg="#333")
        self.question_text.pack(pady=20, padx=20, fill="both", expand=True)

        self.option_buttons_frame = ttk.Frame(self.quiz_frame)
        self.option_buttons_frame.pack(pady=10, fill="x", padx=20) 

        self.selected_option = tk.StringVar(self)
        self.option_buttons = []
        for i in range(5):
            btn = ttk.Radiobutton(self.option_buttons_frame, text=f"{chr(65+i)}) ", variable=self.selected_option, value="",
                                  command=self.record_answer_and_advance, style="TButton")
            btn.pack(anchor="w", pady=5, fill="x", expand=True) 
            self.option_buttons.append(btn)

        nav_buttons_frame = ttk.Frame(self.quiz_frame)
        nav_buttons_frame.pack(pady=20)

        ttk.Button(nav_buttons_frame, text="Önceki", command=self.prev_question).pack(side="left", padx=10, ipadx=10, ipady=5)
        self.question_nav_label = tk.Label(nav_buttons_frame, text="1/10", font=("Arial", 14, "bold"), bg="#f0f2f5")
        self.question_nav_label.pack(side="left", padx=10)
        ttk.Button(nav_buttons_frame, text="Sonraki", command=self.next_question_manual).pack(side="left", padx=10, ipadx=10, ipady=5)
        
        ttk.Button(nav_buttons_frame, text="İpucu Göster", command=self.show_hint).pack(side="left", padx=10, ipadx=10, ipady=5)

        ttk.Button(nav_buttons_frame, text="Sınavı Bitir", command=self.end_quiz_prompt).pack(side="left", padx=30, ipadx=20, ipady=10)

    def load_question(self):
        if self.current_question_index < len(self.quiz_questions):
            question_data = self.quiz_questions[self.current_question_index]
            self.question_text.config(state="normal")
            self.question_text.delete(1.0, tk.END)
            self.question_text.insert(tk.END, question_data['question'])
            self.question_text.config(state="disabled")

            options = question_data['options']
            if not self.user_answers[self.current_question_index]:
                random.shuffle(options)
                question_data['shuffled_options'] = options 
            else:
                options = question_data.get('shuffled_options', options)

            self.selected_option.set(self.user_answers[self.current_question_index])

            for i, option in enumerate(options):
                self.option_buttons[i].config(text=f"{chr(65+i)}) {option}", value=option)
                self.option_buttons[i].pack(anchor="w", pady=5, fill="x", expand=True) 

            if self.user_answers[self.current_question_index]:
                self.selected_option.set(self.user_answers[self.current_question_index])
            else:
                self.selected_option.set("")

            self.question_nav_label.config(text=f"{self.current_question_index + 1}/{len(self.quiz_questions)}")
        else:
            self.end_quiz() 

    def show_hint(self):
        """Mevcut sorunun ipucunu gösterir."""
        current_question = self.quiz_questions[self.current_question_index]
        hint = current_question.get('hint', 'Bu soru için ipucu bulunmamaktadır.')
        messagebox.showinfo("İpucu", hint)


    def record_answer_and_advance(self):
        # Cevabı kaydet
        self.user_answers[self.current_question_index] = self.selected_option.get()
        self.current_quiz_state["user_answers"] = self.user_answers
        self.current_quiz_state["current_question_index"] = self.current_question_index

        # Otomatik olarak bir sonraki soruya geç
        if self.current_question_index < len(self.quiz_questions) - 1:
            self.current_question_index += 1
            self.load_question()
        else:
            # Son soruya gelindiyse ve cevaplandıysa sınavı bitir
            self.end_quiz()

    def next_question_manual(self): 
        if self.current_question_index < len(self.quiz_questions) - 1:
            self.current_question_index += 1
            self.load_question()
        else:
            messagebox.showinfo("Bilgi", "Son soruya ulaştınız.")

    def prev_question(self):
        if self.current_question_index > 0:
            self.current_question_index -= 1
            self.load_question()
        else:
            messagebox.showinfo("Bilgi", "İlk sorudasınız.")

    def end_quiz_prompt(self):
        unanswered_questions = [i for i, answer in enumerate(self.user_answers) if not answer]
        if unanswered_questions:
            if messagebox.askyesno("Sınavı Bitir", f"Henüz cevaplamadığınız {len(unanswered_questions)} soru var. Sınavı bitirmek istediğinizden emin misiniz?"):
                self.end_quiz()
        else:
            self.end_quiz()

    def end_quiz(self):
        clear_current_quiz_state()

        self.correct_answers_count = 0
        self.wrong_answers_count = 0
        self.unanswered_count = 0 # YENİ: Boş bırakılan sorular için sayıcı
        self.wrong_questions_details = []

        for i, question_data in enumerate(self.quiz_questions):
            user_ans = self.user_answers[i]
            correct_ans = question_data['correct_answer']

            if not user_ans: # YENİ: Eğer cevap boş bırakıldıysa
                self.unanswered_count += 1
            elif user_ans == correct_ans:
                self.correct_answers_count += 1
            else:
                self.wrong_answers_count += 1
                self.wrong_questions_details.append({
                    'question': question_data['question'],
                    'options': question_data['options'],
                    'correct_answer': correct_ans,
                    'user_answer': user_ans,
                    'category': question_data.get('category', 'Bilinmiyor'),
                    'difficulty': question_data.get('difficulty', 'Bilinmiyor'),
                    'topic': question_data.get('topic', 'Bilinmiyor'),
                    'wrong_answer_explanation': question_data.get('wrong_answer_explanation', 'Bu soru için açıklama bulunmamaktadır.') 
                })

        quiz_end_time = datetime.now()
        duration = quiz_end_time - self.quiz_start_time
        duration_str = str(duration).split('.')[0]

        # Net hesaplaması: 4 yanlış 1 doğruyu götürür
        net_score = self.correct_answers_count - (self.wrong_answers_count / 4)
        # Net skorunu en yakın çeyrek sayıya yuvarlayabiliriz veya sadece float bırakabiliriz.
        # Genellikle netler ondalıklı gösterilir, bu yüzden float bırakmak daha doğru olabilir.
        # Eğer tam sayı net isteniyorsa: net_score = math.floor(net_score) veya round(net_score)

        score_entry = {
            'date': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            'quiz_type': self.quiz_type,
            'category': self.quiz_category,
            'difficulty': self.quiz_difficulty,
            'topic': self.quiz_topic,
            'total_questions': len(self.quiz_questions),
            'correct': self.correct_answers_count,
            'wrong': self.wrong_answers_count,
            'unanswered': self.unanswered_count, # YENİ: Boş bırakılanları kaydet
            'net_score': net_score, # YENİ: Net skoru kaydet
            'duration': duration_str,
            'wrong_answers_details': self.wrong_questions_details
        }
        save_past_score(score_entry)
        self.past_scores = load_past_scores()

        result_message = (
            f"Doğru: {self.correct_answers_count}\n"
            f"Yanlış: {self.wrong_answers_count}\n"
            f"Boş Bırakılan: {self.unanswered_count}\n" 
            f"Net: {net_score:.2f}\n" # YENİ: Net skoru göster
            f"Süre: {duration_str}"
        )
        # YENİ: Çalışılması gereken konuları öner
        study_suggestion = self.suggest_study_topics(self.wrong_questions_details)
        if study_suggestion:
            result_message += f"\n\nÇalışmanız Gereken Konular:\n{study_suggestion}"

        messagebox.showinfo("Sınav Sonuçları", result_message)

        self.show_frame(self.main_menu_frame)

    # YENİ: Çalışılması gereken konuları öneren fonksiyon
    def suggest_study_topics(self, wrong_answers_details):
        topics_to_study = set()
        for q_detail in wrong_answers_details:
            topics_to_study.add(q_detail.get('topic', 'Genel'))
        
        if topics_to_study:
            return ", ".join(sorted(list(topics_to_study)))
        return ""

    def create_past_scores_tab(self):
        self.past_scores_frame = ttk.Frame(self)
        self.frames["past_scores"] = self.past_scores_frame

        tk.Label(self.past_scores_frame, text="Geçmiş Netleriniz", font=("Arial", 24, "bold"), bg="#f0f2f5", fg="#333").pack(pady=30)

        # YENİ: "Boş" ve "Net" sütunları eklendi
        columns = ("Tarih", "Sınav Tipi", "Kategori", "Konu", "Soru Sayısı", "Doğru", "Yanlış", "Boş", "Net", "Süre")
        self.past_scores_tree = ttk.Treeview(self.past_scores_frame, columns=columns, show="headings")
        self.past_scores_tree.pack(pady=10, padx=20, fill="both", expand=True)

        for col in columns:
            self.past_scores_tree.heading(col, text=col, anchor="w")
            self.past_scores_tree.column(col, width=100, anchor="w")
        self.past_scores_tree.column("Konu", width=120)
        self.past_scores_tree.column("Boş", width=70) 
        self.past_scores_tree.column("Net", width=70) # YENİ: Net sütun genişliği

        scrollbar = ttk.Scrollbar(self.past_scores_frame, orient="vertical", command=self.past_scores_tree.yview)
        scrollbar.pack(side="right", fill="y")
        self.past_scores_tree.configure(yscrollcommand=scrollbar.set)

        tk.Label(self.past_scores_frame, text="Geçmiş netlerinizi burada görüntüleyebilirsiniz.", font=("Arial", 15), bg="#f0f2f5").pack(pady=8)

        button_frame = ttk.Frame(self.past_scores_frame)
        button_frame.pack(pady=10)

        ttk.Button(button_frame, text="Yanlış Cevapları Gör", command=self.show_selected_wrong_answers).pack(side="left", padx=10, ipadx=20, ipady=10)
        ttk.Button(button_frame, text="Yanlışları Dosyaya Aktar", command=self.export_wrong_answers_to_file).pack(side="left", padx=10, ipadx=20, ipady=10) # YENİ: Dosyaya aktar butonu
        ttk.Button(button_frame, text="Geçmiş Netleri Temizle", command=self.clear_past_scores).pack(side="left", padx=10, ipadx=20, ipady=10) # YENİ: Temizle butonu

        back_to_menu_button = ttk.Button(self.past_scores_frame, text="Ana Menüye Dön", command=lambda: self.show_frame(self.main_menu_frame))
        back_to_menu_button.pack(pady=30, ipadx=20, ipady=10)

    def populate_past_scores_tab(self):
        for item in self.past_scores_tree.get_children():
            self.past_scores_tree.delete(item)

        self.past_scores = load_past_scores()
        for score_entry in self.past_scores:
            self.past_scores_tree.insert("", "end", values=(
                score_entry.get('date', 'Bilinmiyor'),
                score_entry.get('quiz_type', 'Bilinmiyor').capitalize(),
                score_entry.get('category', 'Bilinmiyor').capitalize(),
                score_entry.get('topic', 'Bilinmiyor').capitalize(),
                score_entry.get('total_questions', 0),
                score_entry.get('correct', 0),
                score_entry.get('wrong', 0),
                score_entry.get('unanswered', 0), 
                f"{score_entry.get('net_score', 0):.2f}", # YENİ: Net skoru göster
                score_entry.get('duration', 'Bilinmiyor')
            ), tags=('record',))

    # YENİ: Geçmiş netleri temizleme fonksiyonu
    def clear_past_scores(self):
        if messagebox.askyesno("Geçmiş Netleri Temizle", "Tüm geçmiş sınav sonuçlarını silmek istediğinizden emin misiniz? Bu işlem geri alınamaz."):
            try:
                with open(PAST_SCORES_FILE, 'w', encoding='utf-8') as f:
                    json.dump([], f, ensure_ascii=False, indent=4)
                self.past_scores = []
                self.populate_past_scores_tab()
                messagebox.showinfo("Başarılı", "Geçmiş sınav sonuçları başarıyla temizlendi.")
                print("DEBUG: Geçmiş sınav sonuçları temizlendi.")
            except IOError as e:
                messagebox.showerror("Hata", f"Geçmiş sonuçlar temizlenirken bir hata oluştu: {e}")
                print(f"ERROR: Geçmiş sonuçlar temizlenirken hata: {e}")
        else:
            messagebox.showinfo("İptal Edildi", "Geçmiş netleri temizleme işlemi iptal edildi.")
            print("DEBUG: Geçmiş netleri temizleme işlemi iptal edildi.")

    # YENİ: Yanlış cevapları dosyaya aktarma fonksiyonu
    def export_wrong_answers_to_file(self):
        selected_item = self.past_scores_tree.selection()
        if not selected_item:
            messagebox.showwarning("Seçim Yok", "Lütfen yanlışlarını dışa aktarmak istediğiniz bir sınav sonucunu seçin.")
            return

        item_index = self.past_scores_tree.index(selected_item[0])
        selected_score_entry = self.past_scores[item_index]

        wrong_details = selected_score_entry.get('wrong_answers_details', [])

        if not wrong_details:
            messagebox.showinfo("Bilgi", "Bu sınavda yanlış cevaplanan soru bulunmamaktadır.")
            return

        file_path = filedialog.asksaveasfilename(
            defaultextension=".html",
            filetypes=[("HTML Files", "*.html"), ("All Files", "*.*")],
            title="Yanlış Cevapları Kaydet",
            initialfile=f"Yanlis_Cevaplar_{datetime.now().strftime('%Y%m%d_%H%M%S')}.html"
        )
        if not file_path:
            messagebox.showinfo("İptal Edildi", "Dosya kaydetme işlemi iptal edildi.")
            return

        html_content = """
        <!DOCTYPE html>
        <html lang="tr">
        <head>
            <meta charset="UTF-8">
            <meta name="viewport" content="width=device-width, initial-scale=1.0">
            <title>Yanlış Cevaplanan Sorular</title>
            <style>
                body { font-family: Arial, sans-serif; margin: 20px; background-color: #f4f4f4; color: #333; }
                .container { max-width: 900px; margin: auto; background-color: #fff; padding: 20px; border-radius: 8px; box-shadow: 0 0 10px rgba(0,0,0,0.1); }
                h1 { color: #2c3e50; text-align: center; margin-bottom: 30px; }
                .question-block { border: 1px solid #ddd; padding: 15px; margin-bottom: 20px; border-radius: 5px; background-color: #f9f9f9; }
                .question-block h3 { color: #34495e; margin-top: 0; }
                .correct-answer { color: green; font-weight: bold; }
                .user-answer { color: red; font-weight: bold; }
                .explanation { margin-top: 10px; padding: 10px; background-color: #e9ecef; border-left: 4px solid #007bff; }
                .details { font-size: 0.9em; color: #666; margin-top: 5px; }
                hr { border: 0; border-top: 1px dashed #ccc; margin: 25px 0; }
            </style>
        </head>
        <body>
            <div class="container">
                <h1>Yanlış Cevaplanan Sorular</h1>
                <p><strong>Sınav Tarihi:</strong> """ + selected_score_entry.get('date', 'Bilinmiyor') + """</p>
                <p><strong>Sınav Tipi:</strong> """ + selected_score_entry.get('quiz_type', 'Bilinmiyor').capitalize() + """</p>
                <p><strong>Kategori:</strong> """ + selected_score_entry.get('category', 'Bilinmiyor').capitalize() + """</p>
                <p><strong>Konu:</strong> """ + selected_score_entry.get('topic', 'Bilinmiyor').capitalize() + """</p>
                <hr>
        """

        for i, detail in enumerate(wrong_details):
            html_content += f"""
                <div class="question-block">
                    <h3>Soru {i+1}:</h3>
                    <p>{detail.get('question', 'Soru metni bulunamadı.')}</p>
                    <p><strong>Doğru Cevap:</strong> <span class="correct-answer">{detail.get('correct_answer', 'Bilinmiyor')}</span></p>
                    <p><strong>Sizin Cevabınız:</strong> <span class="user-answer">{detail.get('user_answer', 'Cevap Yok')}</span></p>
                    <div class="explanation">
                        <strong>Açıklama:</strong>
                        <p>{detail.get('wrong_answer_explanation', 'Açıklama yok.')}</p>
                    </div>
                    <p class="details">
                        <strong>Kategori:</strong> {detail.get('category', 'Bilinmiyor').capitalize()}, 
                        <strong>Zorluk:</strong> {detail.get('difficulty', 'Bilinmiyor').capitalize()}, 
                        <strong>Konu:</strong> {detail.get('topic', 'Bilinmiyor').capitalize()}
                    </p>
                </div>
            """
        
        # YENİ: Çalışılması gereken konuları HTML dosyasına ekle
        study_suggestion_html = self.suggest_study_topics(wrong_details)
        if study_suggestion_html:
            html_content += f"""
                <div class="explanation" style="margin-top: 30px; border-left-color: #28a745;">
                    <h3>Çalışmanız Gereken Konular:</h3>
                    <p>{study_suggestion_html}</p>
                </div>
            """

        html_content += """
            </div>
        </body>
        </html>
        """

        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(html_content)
            messagebox.showinfo("Başarılı", f"Yanlış cevaplar başarıyla '{os.path.basename(file_path)}' dosyasına aktarıldı.")
            print(f"DEBUG: Yanlış cevaplar HTML dosyasına aktarıldı: {file_path}")
        except IOError as e:
            messagebox.showerror("Hata", f"Dosyaya yazılırken bir hata oluştu: {e}")
            print(f"ERROR: Dosyaya yazılırken bir hata oluştu: {e}")


    def show_selected_wrong_answers(self):
        selected_item = self.past_scores_tree.selection()
        if not selected_item:
            messagebox.showwarning("Seçim Yok", "Lütfen detaylarını görmek istediğiniz bir sınav sonucunu seçin.")
            return

        item_index = self.past_scores_tree.index(selected_item[0])
        selected_score_entry = self.past_scores[item_index]

        wrong_details = selected_score_entry.get('wrong_answers_details', [])

        if not wrong_details:
            messagebox.showinfo("Bilgi", "Bu sınavda yanlış cevaplanan soru bulunmamaktadır.")
            return

        self.display_wrong_answers_window(wrong_details)

    def display_wrong_answers_window(self, wrong_details):
        wrong_window = tk.Toplevel(self)
        wrong_window.title("Yanlış Cevaplanan Sorular")
        wrong_window.geometry("1000x700")
        wrong_window.transient(self)
        wrong_window.grab_set()

        tk.Label(wrong_window, text="Yanlış Cevaplanan Sorular", font=("Arial", 20, "bold"), bg="#f0f2f5", fg="#333").pack(pady=20)

        columns = ("Kategori", "Zorluk", "Konu", "Soru", "Doğru Cevap", "Sizin Cevabınız", "Açıklama")
        wrong_questions_tree = ttk.Treeview(wrong_window, columns=columns, show="headings")
        wrong_questions_tree.pack(pady=10, padx=20, fill="both", expand=True)

        for col in columns:
            wrong_questions_tree.heading(col, text=col, anchor="w")
            wrong_questions_tree.column(col, width=120, anchor="w")
        wrong_questions_tree.column("Soru", width=250) 
        wrong_questions_tree.column("Açıklama", width=250) 

        scrollbar = ttk.Scrollbar(wrong_questions_tree, orient="vertical", command=wrong_questions_tree.yview)
        scrollbar.pack(side="right", fill="y")
        wrong_questions_tree.configure(yscrollcommand=scrollbar.set)

        for detail in wrong_details:
            wrong_questions_tree.insert("", "end", values=(
                detail.get('category', 'Bilinmiyor').capitalize(),
                detail.get('difficulty', 'Bilinmiyor').capitalize(),
                detail.get('topic', 'Bilinmiyor').capitalize(),
                detail.get('question', 'Bilinmiyor'),
                detail.get('correct_answer', 'Bilinmiyor'),
                detail.get('user_answer', 'Cevap Yok'),
                detail.get('wrong_answer_explanation', 'Açıklama yok.') 
            ))
        
        # YENİ: Çalışılması gereken konuları yanlış cevaplar penceresinde göster
        study_suggestion_text = self.suggest_study_topics(wrong_details)
        if study_suggestion_text:
            tk.Label(wrong_window, text=f"Çalışmanız Gereken Konular:\n{study_suggestion_text}", 
                     font=("Arial", 12, "bold"), bg="#f0f2f5", fg="#007bff", wraplength=900, justify="center").pack(pady=10)


        ttk.Button(wrong_window, text="Kapat", command=wrong_window.destroy).pack(pady=20, ipadx=10, ipady=5)

    def create_admin_login_frame(self):
        self.admin_login_frame = ttk.Frame(self)
        self.frames["admin_login"] = self.admin_login_frame

        tk.Label(self.admin_login_frame, text="Yönetim Paneli Girişi", font=("Arial", 24, "bold"), bg="#f0f2f5", fg="#333").pack(pady=50)

        tk.Label(self.admin_login_frame, text="Şifre kontrolü devre dışı bırakıldı.", font=("Arial", 14), bg="#f0f2f5").pack(pady=20)

        ttk.Button(self.admin_login_frame, text="Yönetim Paneline Git", command=self.admin_login_direct).pack(pady=20, ipadx=20, ipady=10)
        ttk.Button(self.admin_login_frame, text="Ana Menüye Dön", command=lambda: self.show_frame(self.main_menu_frame)).pack(pady=10, ipadx=20, ipady=10)

    def admin_login_direct(self): 
        global admin_logged_in
        admin_logged_in = True
        messagebox.showinfo("Giriş Başarılı", "Yönetim paneline hoş geldiniz!")
        self.show_frame(self.admin_panel_frame)
        self.populate_admin_question_list()
        self.populate_admin_topics_list() 

    def admin_login(self): 
        pass

    def create_admin_panel(self):
        self.admin_panel_frame = ttk.Frame(self)
        self.frames["admin_panel"] = self.admin_panel_frame

        tk.Label(self.admin_panel_frame, text="Yönetim Paneli", font=("Arial", 28, "bold"), bg="#f0f2f5", fg="#333").pack(pady=30)

        self.admin_notebook = ttk.Notebook(self.admin_panel_frame)
        self.admin_notebook.pack(pady=10, padx=20, fill="both", expand=True)

        self.add_question_tab = ttk.Frame(self.admin_notebook)
        self.admin_notebook.add(self.add_question_tab, text="Tek Soru Ekle")
        self.create_add_question_tab(self.add_question_tab)

        self.bulk_add_question_tab = ttk.Frame(self.admin_notebook)
        self.admin_notebook.add(self.bulk_add_question_tab, text="Toplu Soru Ekle")
        self.create_bulk_add_question_tab(self.bulk_add_question_tab)

        self.manage_questions_tab = ttk.Frame(self.admin_notebook)
        self.admin_notebook.add(self.manage_questions_tab, text="Soru Yönetimi")
        self.create_manage_questions_tab(self.manage_questions_tab)

        self.manage_topics_tab = ttk.Frame(self.admin_notebook)
        self.admin_notebook.add(self.manage_topics_tab, text="Konu Yönetimi")
        self.create_manage_topics_tab(self.manage_topics_tab)

        ttk.Button(self.admin_panel_frame, text="Ana Menüye Dön", command=self.admin_logout).pack(pady=20, ipadx=20, ipady=10)

    def admin_logout(self):
        global admin_logged_in
        admin_logged_in = False
        self.show_frame(self.main_menu_frame)

    # Yinelenen soru kontrolü için yardımcı fonksiyon
    def _is_question_duplicate(self, new_question_data, exclude_original=None):
        """
        Verilen sorunun halihazırda veritabanında (aynı kategori, zorluk ve konu içinde)
        aynı soru metni, seçenekler ve doğru cevap ile olup olmadığını kontrol eder.
        exclude_original: Düzenleme sırasında orijinal soruyu kontrol dışında tutmak için kullanılır.
        """
        new_q_text = new_question_data['question'].strip()
        new_q_options = sorted([opt.strip() for opt in new_question_data['options']])
        new_q_correct_ans = new_question_data['correct_answer'].strip()
        new_q_category = new_question_data['category'].lower()
        new_q_difficulty = new_question_data['difficulty'].lower()
        new_q_topic = new_question_data['topic'].strip().lower() 

        print(f"DEBUG: Yinelenen soru kontrolü başlatıldı. Yeni soru: Kategori='{new_q_category}', Zorluk='{new_q_difficulty}', Konu='{new_q_topic}', Soru='{new_q_text[:50]}...'")

        if new_q_category in self.all_questions:
            if new_q_difficulty in self.all_questions[new_q_category]:
                for existing_q in self.all_questions[new_q_category][new_q_difficulty]:
                    if exclude_original and existing_q is exclude_original:
                        continue

                    existing_q_text = existing_q['question'].strip()
                    existing_q_options = sorted([opt.strip() for opt in existing_q['options']])
                    existing_q_correct_ans = existing_q['correct_answer'].strip()
                    existing_q_topic = existing_q.get('topic', 'Genel').strip().lower() 

                    if (new_q_text == existing_q_text and
                        new_q_options == existing_q_options and
                        new_q_correct_ans == existing_q_correct_ans and
                        new_q_topic == existing_q_topic):
                        print(f"DEBUG: Yinelenen soru bulundu: '{new_q_text[:50]}...'")
                        return True
        print("DEBUG: Yinelenen soru bulunamadı.")
        return False


    def create_add_question_tab(self, parent_frame):
        tk.Label(parent_frame, text="Yeni Soru Ekle", font=("Arial", 20, "bold"), bg="#f0f2f5", fg="#333").pack(pady=20)

        category_frame = ttk.Frame(parent_frame)
        category_frame.pack(pady=5)
        tk.Label(category_frame, text="Kategori:", font=("Arial", 12), bg="#f0f2f5").pack(side="left", padx=5)
        self.admin_category_var = tk.StringVar(self)
        self.admin_category_var.set("tarih")
        categories = ["tarih", "cografya", "vatandaslik", "genelkultur"]
        ttk.OptionMenu(category_frame, self.admin_category_var, self.admin_category_var.get(), *categories).pack(side="left")

        difficulty_frame = ttk.Frame(parent_frame)
        difficulty_frame.pack(pady=5)
        tk.Label(difficulty_frame, text="Zorluk:", font=("Arial", 12), bg="#f0f2f5").pack(side="left", padx=5)
        self.admin_difficulty_var = tk.StringVar(self)
        self.admin_difficulty_var.set("orta")
        difficulties = ["kolay", "orta", "zor", "ösym sordu"]
        ttk.OptionMenu(difficulty_frame, self.admin_difficulty_var, self.admin_difficulty_var.get(), *difficulties).pack(side="left")

        topic_frame = ttk.Frame(parent_frame)
        topic_frame.pack(pady=5)
        tk.Label(topic_frame, text="Konu:", font=("Arial", 12), bg="#f0f2f5").pack(side="left", padx=5)
        self.admin_topic_entry = ttk.Entry(topic_frame, width=40, font=("Arial", 12))
        self.admin_topic_entry.pack(side="left", expand=True, fill="x")

        tk.Label(parent_frame, text="Soru Metni:", font=("Arial", 12), bg="#f0f2f5").pack(pady=5)
        self.admin_question_text = scrolledtext.ScrolledText(parent_frame, wrap=tk.WORD, height=5, font=("Arial", 12))
        self.admin_question_text.pack(pady=5, padx=20, fill="x")

        self.admin_options_entries = []
        self.admin_correct_answer_var = tk.StringVar(self)
        self.admin_correct_answer_var.set("")

        options_label_frame = ttk.LabelFrame(parent_frame, text="Seçenekler ve Doğru Cevap", padding=10)
        options_label_frame.pack(pady=10, padx=20, fill="x")

        for i in range(5):
            option_frame = ttk.Frame(options_label_frame)
            option_frame.pack(pady=2, fill="x")
            tk.Label(option_frame, text=f"Seçenek {chr(65+i)}:", font=("Arial", 10), bg="#f0f2f5").pack(side="left", padx=5)
            entry = ttk.Entry(option_frame, width=60, font=("Arial", 10))
            entry.pack(side="left", expand=True, fill="x")
            self.admin_options_entries.append(entry)

            radio_btn = ttk.Radiobutton(option_frame, variable=self.admin_correct_answer_var, value=entry.get())
            radio_btn.pack(side="right", padx=5)
            entry.bind("<KeyRelease>", lambda event, e=entry, r=radio_btn: r.config(value=e.get()))

        # Yeni ipucu alanı
        tk.Label(parent_frame, text="İpucu (Sınav Sırasında Görünür):", font=("Arial", 12), bg="#f0f2f5").pack(pady=5)
        self.admin_hint_text = scrolledtext.ScrolledText(parent_frame, wrap=tk.WORD, height=3, font=("Arial", 12))
        self.admin_hint_text.pack(pady=5, padx=20, fill="x")

        # Yeni yanlış cevap açıklaması alanı
        tk.Label(parent_frame, text="Yanlış Cevap Açıklaması (Sınav Sonunda Görünür):", font=("Arial", 12), bg="#f0f2f5").pack(pady=5)
        self.admin_wrong_explanation_text = scrolledtext.ScrolledText(parent_frame, wrap=tk.WORD, height=5, font=("Arial", 12))
        self.admin_wrong_explanation_text.pack(pady=5, padx=20, fill="x")


        ttk.Button(parent_frame, text="Soru Ekle", command=self.add_question).pack(pady=20, ipadx=20, ipady=10)
        ttk.Button(parent_frame, text="Ana Menüye Dön", command=self.admin_logout).pack(pady=10, ipadx=20, ipady=10) 


    def add_question(self):
        category = self.admin_category_var.get()
        difficulty = self.admin_difficulty_var.get()
        topic = self.admin_topic_entry.get().strip()
        question_text = self.admin_question_text.get(1.0, tk.END).strip()
        options = [entry.get().strip() for entry in self.admin_options_entries]
        correct_answer = self.admin_correct_answer_var.get().strip()
        hint = self.admin_hint_text.get(1.0, tk.END).strip() 
        wrong_answer_explanation = self.admin_wrong_explanation_text.get(1.0, tk.END).strip() 

        if not question_text or not all(options) or not correct_answer or not topic:
            messagebox.showerror("Hata", "Lütfen tüm temel alanları (Soru, Seçenekler, Konu, Doğru Cevap) doldurun.")
            return
        if correct_answer not in options:
            messagebox.showerror("Hata", "Doğru cevap, seçeneklerden biri olmalıdır.")
            return

        new_question = {
            "question": question_text,
            "options": options,
            "correct_answer": correct_answer,
            "category": category,
            "difficulty": difficulty,
            "topic": topic,
            "hint": hint, 
            "wrong_answer_explanation": wrong_answer_explanation 
        }

        # Yinelenen soru kontrolü
        if self._is_question_duplicate(new_question):
            messagebox.showerror("Hata", "Bu soru (aynı kategori, zorluk ve konu ile) zaten mevcut. Lütfen farklı bir soru girin veya mevcut olanı düzenleyin.")
            print("ERROR: Soru ekleme: Yinelenen soru.")
            return

        if category not in self.all_questions:
            self.all_questions[category] = {}
        if difficulty not in self.all_questions[category]:
            self.all_questions[category][difficulty] = []

        self.all_questions[category][difficulty].append(new_question)
        save_all_questions(self.all_questions)
        messagebox.showinfo("Başarılı", "Soru başarıyla eklendi!")

        self.admin_question_text.delete(1.0, tk.END)
        for entry in self.admin_options_entries:
            entry.delete(0, tk.END)
        self.admin_correct_answer_var.set("")
        self.admin_topic_entry.delete(0, tk.END)
        self.admin_hint_text.delete(1.0, tk.END) 
        self.admin_wrong_explanation_text.delete(1.0, tk.END) 
        
        self.populate_admin_question_list()
        self.populate_topics_tree()


    def create_bulk_add_question_tab(self, parent_frame):
        tk.Label(parent_frame, text="Toplu Soru Ekle", font=("Arial", 20, "bold"), bg="#f0f2f5", fg="#333").pack(pady=20)
        
        ttk.Button(parent_frame, text="JSON Dosyasından Soru Yükle", command=self.bulk_upload_questions_from_file).pack(pady=10, ipadx=20, ipady=10)

        tk.Label(parent_frame, text="Soruları aşağıdaki JSON formatında girin:", font=("Arial", 12), bg="#f0f2f5").pack(pady=5)
        
        format_example = """
[
    {
        "category": "tarih",
        "difficulty": "orta",
        "topic": "Kurtuluş Savaşı",
        "question": "Atatürk'ün Samsun'a çıkış tarihi nedir?",
        "options": ["19 Mayıs 1919", "23 Nisan 1920", "29 Ekim 1923", "30 Ağustos 1922", "20 Ocak 1921"],
        "correct_answer": "19 Mayıs 1919",
        "hint": "Bu tarih, Milli Mücadele'nin başlangıcı kabul edilir.",
        "wrong_answer_explanation": "19 Mayıs 1919, Atatürk'ün Samsun'a çıkarak Kurtuluş Savaşı'nı başlattığı tarihtir."
    },
    {
        "category": "cografya",
        "difficulty": "kolay",
        "topic": "Türkiye Coğrafyası",
        "question": "Türkiye'nin en yüksek dağı hangisidir?",
        "options": ["Erciyes", "Nemrut", "Ağrı", "Süphan", "Kaçkar"],
        "correct_answer": "Ağrı",
        "hint": "Bu dağ, Türkiye'nin doğusunda yer alır ve bir efsaneye göre Nuh'un Gemisi buraya inmiştir.",
        "wrong_answer_explanation": "Türkiye'nin en yüksek dağı Ağrı Dağı'dır. Volkanik bir dağ olup, Kars Platosu'nun güneyinde yer alır."
    }
]
        """
        example_text = scrolledtext.ScrolledText(parent_frame, wrap=tk.WORD, height=12, font=("Courier New", 10), state="disabled", bg="#f8f8f8")
        example_text.insert(tk.END, format_example.strip())
        example_text.config(state="disabled")
        example_text.pack(pady=5, padx=20, fill="x")


        tk.Label(parent_frame, text="Soruları buraya yapıştırın:", font=("Arial", 12), bg="#f0f2f5").pack(pady=5)
        self.bulk_question_text_area = scrolledtext.ScrolledText(parent_frame, wrap=tk.WORD, height=15, font=("Arial", 12))
        self.bulk_question_text_area.pack(pady=10, padx=20, fill="both", expand=True)

        ttk.Button(parent_frame, text="Soruları Toplu Ekle", command=self.add_bulk_questions).pack(pady=20, ipadx=20, ipady=10)
        ttk.Button(parent_frame, text="Ana Menüye Dön", command=self.admin_logout).pack(pady=10, ipadx=20, ipady=10) 


    def bulk_upload_questions_from_file(self):
        print("DEBUG: JSON dosyasından soru yükleme başlatıldı.")
        file_path = filedialog.askopenfilename(
            title="Soru JSON Dosyası Seçin",
            filetypes=[("JSON Files", "*.json")]
        )
        if not file_path:
            print("DEBUG: Dosya seçimi iptal edildi.")
            return

        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                new_questions_data = json.load(f)
            print(f"DEBUG: '{file_path}' dosyası başarıyla okundu.")

            added_count = 0
            if isinstance(new_questions_data, dict):
                for category, difficulties in new_questions_data.items():
                    category = category.lower() 
                    if category not in self.all_questions:
                        self.all_questions[category] = {}
                        for diff in ["kolay", "orta", "zor", "ösym sordu"]:
                            if diff not in self.all_questions[category]:
                                self.all_questions[category][diff] = []
                        print(f"DEBUG: Yeni kategori '{category}' oluşturuldu.")

                    if isinstance(difficulties, dict):
                        for difficulty, questions_list in difficulties.items():
                            difficulty = difficulty.lower() 
                            if difficulty not in self.all_questions[category]:
                                self.all_questions[category][difficulty] = []
                            print(f"DEBUG: Kategori '{category}' altında zorluk '{difficulty}' kontrol edildi/oluşturuldu.")

                            if isinstance(questions_list, list):
                                for question in questions_list:
                                    if all(k in question for k in ['question', 'options', 'correct_answer']):
                                        question['category'] = question.get('category', category)
                                        question['difficulty'] = question.get('difficulty', difficulty)
                                        question['topic'] = question.get('topic', 'Genel').strip() 
                                        question['hint'] = question.get('hint', '') 
                                        question['wrong_answer_explanation'] = question.get('wrong_answer_explanation', '') 

                                        if self._is_question_duplicate(question):
                                            print(f"WARNING: Toplu yüklemede yinelenen soru atlandı: '{question.get('question', 'Bilinmeyen Soru')[:50]}...'")
                                            continue 

                                        self.all_questions[category][difficulty].append(question)
                                        added_count += 1
                                    else:
                                        print(f"UYARI: Geçersiz soru formatı atlandı: {question.get('question', 'Bilinmeyen Soru')}")
                            else:
                                print(f"UYARI: {category}/{difficulty} altındaki sorular liste formatında değil, atlandı.")
                    else:
                        print(f"UYARI: {category} altındaki zorluk seviyeleri sözlük formatında değil, atlandı.")
            else:
                messagebox.showerror("Hata", "Yüklenen JSON dosyası beklenen formatta değil. Lütfen 'kategori: {zorluk: [sorular]}' yapısını kontrol edin.")
                print("ERROR: Yüklenen JSON dosyası beklenen formatta değil.")
                return

            save_all_questions(self.all_questions) 
            self.populate_admin_question_list() 
            self.populate_topics_tree() 
            messagebox.showinfo("Başarılı", f"{added_count} soru başarıyla yüklendi ve kaydedildi.")
            print(f"DEBUG: {added_count} soru başarıyla yüklendi ve kaydedildi.")

        except json.JSONDecodeError:
            messagebox.showerror("Hata", "Geçersiz JSON dosyası. Lütfen dosya formatını kontrol edin.")
            print("ERROR: Geçersiz JSON dosyası.")
        except Exception as e:
            messagebox.showerror("Hata", f"Sorular yüklenirken bir hata oluştu: {e}")
            print(f"ERROR: Sorular yüklenirken bir hata oluştu: {e}")


    def add_bulk_questions(self):
        print("DEBUG: Metin alanından toplu soru ekleme başlatıldı.")
        json_data = self.bulk_question_text_area.get(1.0, tk.END).strip()
        if not json_data:
            messagebox.showerror("Hata", "Lütfen eklenecek soru JSON verisini girin.")
            print("ERROR: Eklenecek soru JSON verisi boş.")
            return

        try:
            questions_to_add = json.loads(json_data)
            if not isinstance(questions_to_add, list):
                messagebox.showerror("Hata", "JSON verisi bir liste olmalıdır.")
                print("ERROR: JSON verisi bir liste olmalıdır.")
                return

            added_count = 0
            for q_data in questions_to_add:
                required_keys = ["category", "difficulty", "topic", "question", "options", "correct_answer"]
                if not all(key in q_data for key in required_keys):
                    messagebox.showwarning("Uyarı", f"Bir soru eksik veya hatalı bilgi içeriyor, atlandı: {q_data.get('question', 'Bilinmiyor Soru')}")
                    print(f"UYARI: Eksik/hatalı soru atlandı: {q_data.get('question', 'Bilinmiyor Soru')}")
                    continue
                
                if not isinstance(q_data['options'], list) or len(q_data['options']) != 5:
                    messagebox.showwarning("Uyarı", f"Bir soru hatalı seçenek sayısına sahip (5 olmalı), atlandı: {q_data.get('question', 'Bilinmiyor Soru')}")
                    print(f"UYARI: Hatalı seçenek sayısı olan soru atlandı: {q_data.get('question', 'Bilinmiyor Soru')}")
                    continue
                if q_data['correct_answer'] not in q_data['options']:
                    messagebox.showwarning("Uyarı", f"Bir sorunun doğru cevabı seçeneklerde bulunmuyor, atlandı: {q_data.get('question', 'Bilinmiyor Soru')}")
                    print(f"UYARI: Doğru cevabı seçeneklerde olmayan soru atlandı: {q_data.get('question', 'Bilinmiyor Soru')}")
                    continue

                category = q_data['category'].lower()
                difficulty = q_data['difficulty'].lower()
                topic = q_data['topic'].strip()

                q_data['hint'] = q_data.get('hint', '')
                q_data['wrong_answer_explanation'] = q_data.get('wrong_answer_explanation', '')

                if self._is_question_duplicate(q_data):
                    print(f"WARNING: Metin alanından toplu eklemede yinelenen soru atlandı: '{q_data.get('question', 'Bilinmeyen Soru')[:50]}...'")
                    continue 

                if category not in self.all_questions:
                    self.all_questions[category] = {}
                if difficulty not in self.all_questions[category]:
                    self.all_questions[category][difficulty] = []

                self.all_questions[category][difficulty].append(q_data)
                added_count += 1
            
            save_all_questions(self.all_questions)
            messagebox.showinfo("Başarılı", f"{added_count} soru başarıyla eklendi!")
            self.bulk_question_text_area.delete(1.0, tk.END)
            self.populate_admin_question_list()
            self.populate_topics_tree()
            print(f"DEBUG: {added_count} soru metin alanından başarıyla eklendi ve kaydedildi.")

        except json.JSONDecodeError:
            messagebox.showerror("Hata", "Geçersiz JSON formatı. Lütfen kontrol edin.")
            print("ERROR: Geçersiz JSON formatı.")
        except Exception as e:
            messagebox.showerror("Hata", f"Toplu soru eklenirken bir hata oluştu: {e}")
            print(f"ERROR: Toplu soru eklenirken bir hata oluştu: {e}")

    def create_manage_questions_tab(self, parent_frame):
        tk.Label(parent_frame, text="Soruları Yönet", font=("Arial", 20, "bold"), bg="#f0f2f5", fg="#333").pack(pady=20)

        # Soru Sayıları Gösterimi
        self.question_counts_label = tk.Label(parent_frame, text="", font=("Arial", 12, "bold"), bg="#f0f2f5", fg="#333", anchor="w", justify="left")
        self.question_counts_label.pack(pady=10, padx=20, fill="x")

        # Filtreleme seçenekleri
        filter_frame = ttk.Frame(parent_frame)
        filter_frame.pack(pady=10, padx=20, fill="x")

        tk.Label(filter_frame, text="Kategori Filtrele:", font=("Arial", 12), bg="#f0f2f5").pack(side="left", padx=5)
        self.filter_category_var = tk.StringVar(self)
        self.filter_category_var.set("Tümü")
        categories = ["Tümü"] + ["tarih", "cografya", "vatandaslik", "genelkultur"]
        self.filter_category_options = ttk.OptionMenu(filter_frame, self.filter_category_var, self.filter_category_var.get(), *categories, command=self.apply_question_filters)
        self.filter_category_options.pack(side="left", ipadx=5, ipady=5)

        tk.Label(filter_frame, text="Konu Filtrele:", font=("Arial", 12), bg="#f0f2f5").pack(side="left", padx=15)
        self.filter_topic_var = tk.StringVar(self)
        self.filter_topic_var.set("Tümü")
        self.filter_topic_options = ttk.OptionMenu(filter_frame, self.filter_topic_var, self.filter_topic_var.get(), "Tümü", command=self.apply_question_filters)
        self.filter_topic_options.pack(side="left", ipadx=5, ipady=5)
        
        self.filter_category_var.trace_add("write", self.update_filter_topics_options)
        self.update_filter_topics_options() 

        ttk.Button(filter_frame, text="Filtrele", command=self.apply_question_filters).pack(side="left", padx=15, ipadx=10, ipady=5)
        ttk.Button(filter_frame, text="Filtreleri Temizle", command=self.clear_question_filters).pack(side="left", padx=5, ipadx=10, ipady=5)


        columns = ("Kategori", "Zorluk", "Konu", "Soru Metni", "İpucu Özeti", "Açıklama Özeti") 
        self.admin_question_tree = ttk.Treeview(parent_frame, columns=columns, show="headings")
        self.admin_question_tree.pack(pady=10, padx=20, fill="both", expand=True)

        for col in columns:
            self.admin_question_tree.heading(col, text=col, anchor="w")
            self.admin_question_tree.column(col, width=100, anchor="w") 
        self.admin_question_tree.column("Soru Metni", width=200)
        self.admin_question_tree.column("İpucu Özeti", width=150)
        self.admin_question_tree.column("Açıklama Özeti", width=150)

        scrollbar = ttk.Scrollbar(self.admin_question_tree, orient="vertical", command=self.admin_question_tree.yview)
        scrollbar.pack(side="right", fill="y")
        self.admin_question_tree.configure(yscrollcommand=scrollbar.set)

        button_frame = ttk.Frame(parent_frame)
        button_frame.pack(pady=10)
        ttk.Button(button_frame, text="Soru Düzenle", command=self.edit_selected_question).pack(side="left", padx=10, ipadx=10, ipady=5)
        ttk.Button(button_frame, text="Seçili Soruları Sil", command=self.delete_selected_questions).pack(side="left", padx=10, ipadx=10, ipady=5) 
        ttk.Button(button_frame, text="Yinelenenleri Otomatik Sil", command=self.find_and_auto_delete_duplicates).pack(side="left", padx=10, ipadx=10, ipady=5) 
        ttk.Button(button_frame, text="Ana Menüye Dön", command=self.admin_logout).pack(side="left", padx=10, ipadx=10, ipady=5) 

    # Filtreleme seçeneklerini güncelleyen fonksiyon
    def update_filter_topics_options(self, *args):
        selected_category = self.filter_category_var.get().lower()
        topics = set()
        
        if selected_category == "tümü":
            for cat_data in self.all_questions.values():
                for diff_data in cat_data.values():
                    for q in diff_data:
                        topics.add(q.get('topic', 'Genel'))
        elif selected_category in self.all_questions:
            for diff_data in self.all_questions[selected_category].values():
                for q in diff_data:
                    topics.add(q.get('topic', 'Genel'))
        
        menu = self.filter_topic_options["menu"]
        menu.delete(0, "end")
        
        self.filter_topic_var.set("Tümü")
        menu.add_command(label="Tümü", command=tk._setit(self.filter_topic_var, "Tümü"))
        for topic in sorted(list(topics)):
            menu.add_command(label=topic, command=tk._setit(self.filter_topic_var, topic))

    # Filtreleri uygulayan fonksiyon
    def apply_question_filters(self):
        selected_category = self.filter_category_var.get()
        selected_topic = self.filter_topic_var.get()
        self.populate_admin_question_list(filter_category=selected_category, filter_topic=selected_topic)

    # Filtreleri temizleyen fonksiyon
    def clear_question_filters(self):
        self.filter_category_var.set("Tümü")
        self.filter_topic_var.set("Tümü")
        self.update_filter_topics_options() 
        self.populate_admin_question_list() 


    def populate_admin_question_list(self, filter_category="Tümü", filter_topic="Tümü"):
        print(f"DEBUG: Yönetim paneli soru listesi yenileniyor. Filtreler: Kategori='{filter_category}', Konu='{filter_topic}'")
        for item in self.admin_question_tree.get_children():
            self.admin_question_tree.delete(item)

        self.all_questions = load_all_questions() 
        self._question_map = {} 

        filter_category_lower = filter_category.lower()
        filter_topic_lower = filter_topic.lower()

        for category, difficulties in self.all_questions.items():
            if filter_category_lower != "tümü" and category != filter_category_lower:
                continue
            for difficulty, questions in difficulties.items():
                for i, question in enumerate(questions):
                    question_topic_lower = question.get('topic', 'Genel').lower()
                    if filter_topic_lower != "tümü" and question_topic_lower != filter_topic_lower:
                        continue

                    question_identifier = f"{category}|{difficulty}|{question_topic_lower}|{question.get('question', 'Bilinmiyor')}|{i}" 
                    iid_val = f"{hash(question_identifier)}" 

                    hint_summary = question.get('hint', '')
                    if len(hint_summary) > 30: 
                        hint_summary = hint_summary[:27] + "..."

                    explanation_summary = question.get('wrong_answer_explanation', '')
                    if len(explanation_summary) > 30: 
                        explanation_summary = explanation_summary[:27] + "..."

                    self.admin_question_tree.insert("", "end", values=(
                        category.capitalize(),
                        difficulty.capitalize(),
                        question.get('topic', 'Genel').capitalize(),
                        question.get('question', 'Bilinmiyor'),
                        hint_summary, 
                        explanation_summary 
                    ), iid=iid_val)
                    self._question_map[iid_val] = question
        print("DEBUG: Yönetim paneli soru listesi yenilendi (filtreler uygulandı).")
        self._update_question_counts_display() 


    def _update_question_counts_display(self):
        """Toplam ve kategori bazında soru sayılarını hesaplar ve etiketi günceller."""
        print("DEBUG: Soru sayıları gösterimi güncelleniyor...")
        total_questions = 0
        category_counts = {}
        for category, difficulties in self.all_questions.items():
            category_counts[category] = 0
            for difficulty, questions in difficulties.items():
                count = len(questions)
                total_questions += count
                category_counts[category] += count

        display_text = f"Toplam Soru Sayısı: {total_questions}\n"
        for category, count in sorted(category_counts.items()):
            display_text += f"{category.capitalize()}: {count} soru\n"
        
        self.question_counts_label.config(text=display_text)
        print("DEBUG: Soru sayıları gösterimi güncellendi.")


    def edit_selected_question(self):
        selected_items = self.admin_question_tree.selection()
        if not selected_items:
            messagebox.showwarning("Seçim Yok", "Lütfen düzenlemek istediğiniz bir soruyu seçin.")
            return
        if len(selected_items) > 1:
            messagebox.showwarning("Uyarı", "Lütfen aynı anda sadece bir soruyu düzenleyin.")
            return

        item_id = selected_items[0]
        
        if not hasattr(self, '_question_map') or item_id not in self._question_map:
            messagebox.showerror("Hata", "Seçilen soru bilgisi bulunamadı. Lütfen uygulamayı yeniden başlatın.")
            return
        
        found_question = self._question_map[item_id]
        
        original_category = found_question.get('category', 'Bilinmiyor').lower()
        original_difficulty = found_question.get('difficulty', 'Bilinmiyor').lower()
        original_topic = found_question.get('topic', 'Genel')

        self.open_edit_question_window(found_question, original_category, original_difficulty, original_topic)


    def open_edit_question_window(self, question_data, original_category, original_difficulty, original_topic):
        edit_window = tk.Toplevel(self)
        edit_window.title("Soruyu Düzenle")
        edit_window.geometry("800x800") 
        edit_window.transient(self)
        edit_window.grab_set()

        tk.Label(edit_window, text="Soruyu Düzenle", font=("Arial", 20, "bold"), bg="#f0f2f5", fg="#333").pack(pady=20)

        category_frame = ttk.Frame(edit_window)
        category_frame.pack(pady=5)
        tk.Label(category_frame, text="Kategori:", font=("Arial", 12), bg="#f0f2f5").pack(side="left", padx=5)
        edit_category_var = tk.StringVar(edit_window)
        edit_category_var.set(original_category)
        categories = ["tarih", "cografya", "vatandaslik", "genelkultur"]
        ttk.OptionMenu(category_frame, edit_category_var, edit_category_var.get(), *categories).pack(side="left")

        difficulty_frame = ttk.Frame(edit_window)
        difficulty_frame.pack(pady=5)
        tk.Label(difficulty_frame, text="Zorluk:", font=("Arial", 12), bg="#f0f2f5").pack(side="left", padx=5)
        edit_difficulty_var = tk.StringVar(edit_window)
        edit_difficulty_var.set(original_difficulty)
        difficulties = ["kolay", "orta", "zor", "ösym sordu"]
        ttk.OptionMenu(difficulty_frame, edit_difficulty_var, edit_difficulty_var.get(), *difficulties).pack(side="left")

        topic_frame = ttk.Frame(edit_window)
        topic_frame.pack(pady=5)
        tk.Label(topic_frame, text="Konu:", font=("Arial", 12), bg="#f0f2f5").pack(side="left", padx=5)
        edit_topic_entry = ttk.Entry(topic_frame, width=40, font=("Arial", 12))
        edit_topic_entry.pack(side="left", expand=True, fill="x")
        edit_topic_entry.insert(0, original_topic)

        tk.Label(edit_window, text="Soru Metni:", font=("Arial", 12), bg="#f0f2f5").pack(pady=5)
        edit_question_text = scrolledtext.ScrolledText(edit_window, wrap=tk.WORD, height=5, font=("Arial", 12))
        edit_question_text.pack(pady=5, padx=20, fill="x")
        edit_question_text.insert(tk.END, question_data['question'])

        edit_options_entries = []
        edit_correct_answer_var = tk.StringVar(edit_window)

        options_label_frame = ttk.LabelFrame(edit_window, text="Seçenekler ve Doğru Cevap", padding=10)
        options_label_frame.pack(pady=10, padx=20, fill="x")

        for i in range(5):
            option_frame = ttk.Frame(options_label_frame)
            option_frame.pack(pady=2, fill="x")
            tk.Label(option_frame, text=f"Seçenek {chr(65+i)}:", font=("Arial", 10), bg="#f0f2f5").pack(side="left", padx=5)
            entry = ttk.Entry(option_frame, width=60, font=("Arial", 10))
            entry.pack(side="left", expand=True, fill="x")
            edit_options_entries.append(entry)
            if i < len(question_data['options']):
                entry.insert(0, question_data['options'][i])

            radio_btn = ttk.Radiobutton(option_frame, variable=edit_correct_answer_var, value=entry.get())
            radio_btn.pack(side="right", padx=5)
            entry.bind("<KeyRelease>", lambda event, e=entry, r=radio_btn: r.config(value=e.get()))

        edit_correct_answer_var.set(question_data['correct_answer'])

        # İpucu alanı
        tk.Label(edit_window, text="İpucu (Sınav Sırasında Görünür):", font=("Arial", 12), bg="#f0f2f5").pack(pady=5)
        edit_hint_text = scrolledtext.ScrolledText(edit_window, wrap=tk.WORD, height=3, font=("Arial", 12))
        edit_hint_text.pack(pady=5, padx=20, fill="x")
        edit_hint_text.insert(tk.END, question_data.get('hint', ''))

        # Yanlış cevap açıklaması alanı
        tk.Label(edit_window, text="Yanlış Cevap Açıklaması (Sınav Sonunda Görünür):", font=("Arial", 12), bg="#f0f2f5").pack(pady=5)
        edit_wrong_explanation_text = scrolledtext.ScrolledText(edit_window, wrap=tk.WORD, height=5, font=("Arial", 12))
        edit_wrong_explanation_text.pack(pady=5, padx=20, fill="x")
        edit_wrong_explanation_text.insert(tk.END, question_data.get('wrong_answer_explanation', ''))


        ttk.Button(edit_window, text="Değişiklikleri Kaydet", command=lambda: self.save_edited_question(
            edit_window, original_category, original_difficulty, original_topic, question_data,
            edit_category_var.get(), edit_difficulty_var.get(), edit_topic_entry.get().strip(),
            edit_question_text.get(1.0, tk.END).strip(),
            [e.get().strip() for e in edit_options_entries],
            edit_correct_answer_var.get().strip(),
            edit_hint_text.get(1.0, tk.END).strip(), 
            edit_wrong_explanation_text.get(1.0, tk.END).strip() 
        )).pack(pady=20, ipadx=20, ipady=10)

    def save_edited_question(self, edit_window, old_category, old_difficulty, old_topic, original_question_data,
                             new_category, new_difficulty, new_topic, new_question_text, new_options, new_correct_answer,
                             new_hint, new_wrong_explanation): 
        print("DEBUG: Soru düzenleme kaydediliyor...")
        if not new_question_text or not all(new_options) or not new_correct_answer or not new_topic:
            messagebox.showerror("Hata", "Lütfen tüm temel alanları (Soru, Seçenekler, Konu, Doğru Cevap) doldurun.")
            print("ERROR: Soru düzenleme: Eksik alanlar.")
            return
        if new_correct_answer not in new_options:
            messagebox.showerror("Hata", "Doğru cevap, seçeneklerden biri olmalıdır.")
            print("ERROR: Soru düzenleme: Doğru cevap seçeneklerde bulunmuyor.")
            return

        updated_question = {
            "question": new_question_text,
            "options": new_options,
            "correct_answer": new_correct_answer,
            "category": new_category,
            "difficulty": new_difficulty,
            "topic": new_topic,
            "hint": new_hint, 
            "wrong_answer_explanation": new_wrong_explanation 
        }

        # Yinelenen soru kontrolü (düzenlenen orijinal hariç)
        if self._is_question_duplicate(updated_question, exclude_original=original_question_data):
            messagebox.showerror("Hata", "Bu düzenlenmiş soru (aynı kategori, zorluk ve konu ile) zaten başka bir soru olarak mevcut. Lütfen farklı bir düzenleme yapın.")
            print("ERROR: Soru düzenleme: Yinelenen soru.")
            return

        # Eski soruyu listeden kaldır
        questions_list_old = self.all_questions.get(old_category, {}).get(old_difficulty, [])
        question_found_and_removed = False
        for i, q in enumerate(questions_list_old):
            if q is original_question_data: 
                questions_list_old.pop(i)
                question_found_and_removed = True
                print(f"DEBUG: Eski soru listeden kaldırıldı: Kategori={old_category}, Zorluk={old_difficulty}, Konu={old_topic}")
                break
        
        if not question_found_and_removed:
            messagebox.showwarning("Uyarı", "Orjinal soru bulunamadı veya silinemedi. Yeni soru eklenecek.")
            print("WARNING: Orijinal soru bulunamadı veya silinemedi.")

        # Yeni veya güncellenmiş soruyu ekle
        if new_category not in self.all_questions:
            self.all_questions[new_category] = {}
            print(f"DEBUG: Yeni kategori oluşturuldu: {new_category}")
        if new_difficulty not in self.all_questions[new_category]:
            self.all_questions[new_category][new_difficulty] = []
            print(f"DEBUG: Yeni zorluk seviyesi oluşturuldu: {new_difficulty}")

        self.all_questions[new_category][new_difficulty].append(updated_question)
        print(f"DEBUG: Yeni/güncellenmiş soru eklendi: Kategori={new_category}, Zorluk={new_difficulty}, Konu={new_topic}")

        save_all_questions(self.all_questions)
        messagebox.showinfo("Başarılı", "Soru başarıyla güncellendi!")
        edit_window.destroy()
        self.populate_admin_question_list()
        self.populate_topics_tree()
        print("DEBUG: Soru başarıyla güncellendi ve listeler yenilendi.")

    def delete_selected_questions(self): 
        print("DEBUG: Seçili sorular siliniyor...")
        selected_items = self.admin_question_tree.selection()
        if not selected_items:
            messagebox.showwarning("Seçim Yok", "Lütfen silmek istediğiniz soruları seçin.")
            print("WARNING: Silmek için soru seçilmedi.")
            return
        # Silinecek soruların listesini oluştur
        questions_to_delete = []
        for item_id in selected_items:
            if item_id in self._question_map:
                questions_to_delete.append(self._question_map[item_id])

        if not questions_to_delete:
            messagebox.showwarning("Uyarı", "Seçilen soruların bilgisi bulunamadı.")
            print("WARNING: Seçilen soruların bilgisi _question_map içinde bulunamadı.")
            return

        if messagebox.askyesno("Soruları Sil", f"Seçilen {len(questions_to_delete)} soruyu silmek istediğinizden emin misiniz?"):
            deleted_count = 0
            for category, difficulties in list(self.all_questions.items()): 
                for difficulty, questions in list(difficulties.items()): 
                    initial_len = len(questions)
                    self.all_questions[category][difficulty][:] = [q for q in questions if q not in questions_to_delete]
                    deleted_from_this_list = initial_len - len(self.all_questions[category][difficulty])
                    if deleted_from_this_list > 0:
                        print(f"DEBUG: Kategori '{category}', Zorluk '{difficulty}' içinde {deleted_from_this_list} soru silindi.")
                    
                    if not self.all_questions[category][difficulty]:
                        del self.all_questions[category][difficulty]
                        print(f"DEBUG: Zorluk seviyesi '{difficulty}' (kategori '{category}') boş olduğu için silindi.")
                if not self.all_questions[category]:
                    del self.all_questions[category]
                    print(f"DEBUG: Kategori '{category}' boş olduğu için silindi.")

            save_all_questions(self.all_questions)
            messagebox.showinfo("Başarılı", f"{deleted_count} soru başarıyla silindi.")
            self.populate_admin_question_list()
            self.populate_topics_tree()
            print(f"DEBUG: {deleted_count} soru başarıyla silindi ve listeler yenilendi.")
        else:
            messagebox.showinfo("İptal Edildi", "Soru silme işlemi iptal edildi.")
            print("DEBUG: Soru silme işlemi iptal edildi.")

    # Yinelenen soruları bulup otomatik olarak silen fonksiyon
    def find_and_auto_delete_duplicates(self):
        print("DEBUG: Yinelenen sorular aranıyor ve otomatik olarak siliniyor...")
        question_hashes = {} 
        
        for category, difficulties in self.all_questions.items():
            for difficulty, questions in difficulties.items():
                for q_obj in questions:
                    q_text = q_obj['question'].strip()
                    q_options = sorted([opt.strip() for opt in q_obj['options']])
                    q_correct_ans = q_obj['correct_answer'].strip()
                    q_topic = q_obj.get('topic', 'Genel').strip().lower()

                    q_hash_key = (q_text, tuple(q_options), q_correct_ans, q_topic)

                    if q_hash_key not in question_hashes:
                        question_hashes[q_hash_key] = []
                    question_hashes[q_hash_key].append(q_obj)
        
        total_deleted_count = 0
        questions_to_physically_remove = set() 

        for q_hash_key, instances in question_hashes.items():
            if len(instances) > 1: 
                for q_obj_to_delete in instances[1:]:
                    questions_to_physically_remove.add(q_obj_to_delete)
                total_deleted_count += (len(instances) - 1)
                print(f"DEBUG: Yinelenen grup bulundu: '{q_hash_key[0][:50]}...', Tekrar: {len(instances)}, Silinecek: {len(instances) - 1}")

        if not questions_to_physically_remove:
            messagebox.showinfo("Bilgi", "Yinelenen soru bulunamadı.")
            print("DEBUG: Yinelenen soru bulunamadı, silme işlemi yapılmadı.")
            return

        if messagebox.askyesno("Yinelenenleri Otomatik Sil", 
                               f"Toplam {total_deleted_count} adet yinelenen soru bulundu. "
                               "Her yinelenen gruptan bir tanesi hariç diğerleri otomatik olarak silinecektir. "
                               "Devam etmek istediğinizden emin misiniz?"):
            
            for category, difficulties in list(self.all_questions.items()):
                for difficulty, questions in list(difficulties.items()):
                    initial_len = len(questions)
                    self.all_questions[category][difficulty][:] = [q for q in questions if q not in questions_to_physically_remove]
                    deleted_from_this_list = initial_len - len(self.all_questions[category][difficulty])
                    if deleted_from_this_list > 0:
                        print(f"DEBUG: Kategori '{category}', Zorluk '{difficulty}' içinde {deleted_from_this_list} yinelenen soru silindi.")
                    
                    if not self.all_questions[category][difficulty]:
                        del self.all_questions[category][difficulty]
                        print(f"DEBUG: Zorluk seviyesi '{difficulty}' (kategori '{category}') boş olduğu için silindi.")
                if not self.all_questions[category]:
                    del self.all_questions[category]
                    print(f"DEBUG: Kategori '{category}' boş olduğu için silindi.")

            save_all_questions(self.all_questions)
            messagebox.showinfo("Başarılı", f"{total_deleted_count} adet yinelenen soru başarıyla silindi.")
            self.populate_admin_question_list() 
            self.populate_topics_tree() 
            print(f"DEBUG: {total_deleted_count} adet yinelenen soru silindi. Listeler yenilendi.")
        else:
            messagebox.showinfo("İptal Edildi", "Yinelenenleri otomatik silme işlemi iptal edildi.")
            print("DEBUG: Yinelenenleri otomatik silme işlemi iptal edildi.")


    def create_topics_frame(self):
        self.topics_frame = ttk.Frame(self)
        self.frames["topics"] = self.topics_frame

        tk.Label(self.topics_frame, text="Konularım", font=("Arial", 24, "bold"), bg="#f0f2f5", fg="#333").pack(pady=30)

        self.topics_tree = ttk.Treeview(self.topics_frame, columns=("Soru Sayısı",), show="tree headings")
        self.topics_tree.heading("#0", text="Kategori / Konu", anchor="w")
        self.topics_tree.heading("Soru Sayısı", text="Soru Sayısı", anchor="w")
        self.topics_tree.column("#0", width=300)
        self.topics_tree.column("Soru Sayısı", width=100)
        self.topics_tree.pack(pady=10, padx=20, fill="both", expand=True)

        scrollbar = ttk.Scrollbar(self.topics_frame, orient="vertical", command=self.topics_tree.yview)
        scrollbar.pack(side="right", fill="y")
        self.topics_tree.configure(yscrollcommand=scrollbar.set)

        # Püf Noktaları ve Konu Özeti Gösterim Alanları
        details_frame = ttk.Frame(self.topics_frame)
        details_frame.pack(pady=10, padx=20, fill="x")

        tk.Label(details_frame, text="Konu Püf Noktaları:", font=("Arial", 14, "bold"), bg="#f0f2f5", fg="#333").pack(anchor="w", pady=(10, 0))
        self.puf_noktalari_text = scrolledtext.ScrolledText(details_frame, wrap=tk.WORD, height=6, font=("Arial", 12), state="disabled", bg="#e0e6ed", fg="#333")
        self.puf_noktalari_text.pack(pady=(0, 10), fill="x")

        tk.Label(details_frame, text="Konu Özeti:", font=("Arial", 14, "bold"), bg="#f0f2f5", fg="#333").pack(anchor="w", pady=(10, 0))
        self.summary_text = scrolledtext.ScrolledText(details_frame, wrap=tk.WORD, height=10, font=("Arial", 12), state="disabled", bg="#e0e6ed", fg="#333")
        self.summary_text.pack(pady=(0, 10), fill="x")


        self.topics_tree.bind("<<TreeviewSelect>>", self.display_topic_details)


        button_frame = ttk.Frame(self.topics_frame)
        button_frame.pack(pady=10)
        ttk.Button(button_frame, text="Konudan Sınav Başlat", command=self.start_quiz_from_topic).pack(side="left", padx=10, ipadx=10, ipady=5)
        ttk.Button(self.topics_frame, text="Ana Menüye Dön", command=lambda: self.show_frame(self.main_menu_frame)).pack(pady=20, ipadx=20, ipady=10)

    def populate_topics_tree(self):
        print("DEBUG: Konularım ağacı yenileniyor...")
        for item in self.topics_tree.get_children():
            self.topics_tree.delete(item)

        self.topics_data = load_topics_data() 
        self.all_questions = load_all_questions() 

        for category, difficulties in self.all_questions.items():
            category_node = self.topics_tree.insert("", "end", text=category.capitalize(), open=False, iid=category)
            print(f"DEBUG: Kategori '{category}' ağaca eklendi.")
            
            topics_in_category = {}
            for difficulty, questions in difficulties.items():
                for q in questions:
                    topic = q.get('topic', 'Genel')
                    if topic not in topics_in_category:
                        topics_in_category[topic] = 0
                    topics_in_category[topic] += 1
            
            for topic, count in sorted(topics_in_category.items()):
                topic_iid = f"{category}|{topic}"
                self.topics_tree.insert(category_node, "end", text=topic.capitalize(), values=(count,), iid=topic_iid)
                print(f"DEBUG: Konu '{topic}' (Kategori '{category}') ağaca eklendi, Soru Sayısı: {count}")
        
        selected_item = self.topics_tree.selection()
        if selected_item:
            self.display_topic_details() 
            print("DEBUG: Seçili öğenin detayları tekrar yüklendi.")
        else:
            self.puf_noktalari_text.config(state="normal")
            self.puf_noktalari_text.delete(1.0, tk.END)
            self.puf_noktalari_text.insert(tk.END, "Lütfen püf noktalarını görmek için bir konu seçin.")
            self.puf_noktalari_text.config(state="disabled")

            self.summary_text.config(state="normal")
            self.summary_text.delete(1.0, tk.END)
            self.summary_text.insert(tk.END, "Lütfen özetini görmek için bir konu seçin.")
            self.summary_text.config(state="disabled")
            print("DEBUG: Konu detay alanları temizlendi.")
        print("DEBUG: Konularım ağacı yenilendi.")


    def display_topic_details(self, event=None):
        print("DEBUG: Konu detayları görüntüleniyor...")
        selected_item = self.topics_tree.selection()
        
        self.puf_noktalari_text.config(state="normal")
        self.puf_noktalari_text.delete(1.0, tk.END)
        self.summary_text.config(state="normal")
        self.summary_text.delete(1.0, tk.END)

        if not selected_item:
            self.puf_noktalari_text.insert(tk.END, "Lütfen püf noktalarını görmek için bir konu seçin.")
            self.summary_text.insert(tk.END, "Lütfen özetini görmek için bir konu seçin.")
            self.puf_noktalari_text.config(state="disabled")
            self.summary_text.config(state="disabled")
            print("DEBUG: Konu seçilmedi, varsayılan metin gösterildi.")
            return

        item_id = selected_item[0]
        parts = item_id.split('|')

        if len(parts) == 2: 
            category = parts[0] 
            topic = parts[1]    
            print(f"DEBUG: Seçilen konu (display_topic_details): Kategori='{category}', Konu='{topic}'")
            
            topic_data = self.topics_data.get(category, {}).get(topic, {})
            print(f"DEBUG: topics_data'dan alınan ham veri: {topic_data}") 
            
            puf_noktalari = topic_data.get('puf_noktalari', 'Bu konu için püf noktası bulunmamaktadır.')
            summary = topic_data.get('summary', 'Bu konu için özet bulunmamaktadır.')

            self.puf_noktalari_text.insert(tk.END, puf_noktalari)
            self.summary_text.insert(tk.END, summary)
            print(f"DEBUG: Püf noktaları yüklendi. Uzunluk: {len(puf_noktalari)}")
            print(f"DEBUG: Özet yüklendi. Uzunluk: {len(summary)}")
        else: 
            self.puf_noktalari_text.insert(tk.END, "Lütfen püf noktalarını görmek için bir konu seçin.")
            self.summary_text.insert(tk.END, "Lütfen özetini görmek için bir konu seçin.")
            print("DEBUG: Geçersiz seçim (kategori veya boş), varsayılan metin gösterildi.")
        
        self.puf_noktalari_text.config(state="disabled")
        self.summary_text.config(state="disabled")
        print("DEBUG: Konu detayları görüntüleme tamamlandı.")


    def start_quiz_from_topic(self):
        print("DEBUG: Konudan sınav başlatılıyor...")
        selected_item = self.topics_tree.selection()
        if not selected_item:
            messagebox.showwarning("Seçim Yok", "Lütfen sınav başlatmak istediğiniz bir konu seçin.")
            print("WARNING: Sınav başlatmak için konu seçilmedi.")
            return

        item_id = selected_item[0]
        parts = item_id.split('|')

        if len(parts) == 1:
            messagebox.showwarning("Uyarı", "Lütfen bir kategori değil, belirli bir konu seçin.")
            print("WARNING: Kategori seçildi, konu bekleniyor.")
            return
        
        category = parts[0]
        topic = parts[1]
        print(f"DEBUG: Seçilen sınav konusu: Kategori='{category}', Konu='{topic}'")

        questions_for_topic = []
        for difficulty, questions in self.all_questions.get(category, {}).items():
            for q in questions:
                if q.get('topic', 'Genel') == topic:
                    questions_for_topic.append(q)

        if not questions_for_topic:
            messagebox.showwarning("Uyarı", f"Seçilen konu ({topic.capitalize()}) için soru bulunamadı.")
            print(f"WARNING: '{topic}' konusu için soru bulunamadı.")
            return

        num_questions = simpledialog.askinteger("Soru Sayısı", f"'{topic.capitalize()}' konusundan kaç soru çözmek istersiniz?",
                                                parent=self, minvalue=1, maxvalue=len(questions_for_topic))
        if num_questions is None:
            print("DEBUG: Soru sayısı seçimi iptal edildi.")
            return

        if len(questions_for_topic) < num_questions:
            messagebox.showwarning("Uyarı", f"Seçilen konuya uygun yeterli soru yok. Mevcut soru sayısı: {len(questions_for_topic)}")
            num_questions = len(questions_for_topic)
            print(f"WARNING: Yeterli soru yok, soru sayısı {num_questions} olarak ayarlandı.")

        self.quiz_questions = random.sample(questions_for_topic, num_questions)
        self.current_question_index = 0
        self.user_answers = [""] * num_questions
        self.correct_answers_count = 0
        self.wrong_answers_count = 0
        self.unanswered_count = 0 # YENİ: Boş bırakılan sorular için sayıcı
        self.quiz_start_time = datetime.now()
        self.quiz_category = category
        self.quiz_difficulty = "Konudan Sınav"
        self.quiz_topic = topic
        self.quiz_type = "Konudan Sınav"
        self.wrong_questions_details = []

        self.current_quiz_state = {
            "quiz_questions": self.quiz_questions,
            "current_question_index": self.current_question_index,
            "user_answers": self.user_answers,
            "correct_answers_count": self.correct_answers_count,
            "wrong_answers_count": self.wrong_answers_count,
            "unanswered_count": self.unanswered_count, # YENİ: Duruma ekle
            "quiz_start_time": self.quiz_start_time.isoformat(),
            "quiz_category": self.quiz_category,
            "quiz_difficulty": self.quiz_difficulty,
            "quiz_topic": self.quiz_topic,
            "quiz_type": self.quiz_type,
            "wrong_questions_details": self.wrong_questions_details
        }
        self.load_question()
        self.show_frame(self.quiz_frame)
        print("DEBUG: Konudan sınav başlatıldı.")

    def create_manage_topics_tab(self, parent_frame):
        tk.Label(parent_frame, text="Konuları Yönet", font=("Arial", 20, "bold"), bg="#f0f2f5", fg="#333").pack(pady=20)

        columns = ("Konu Adı", "Püf Noktaları Özeti", "Konu Özeti Özeti") 
        self.admin_topics_tree = ttk.Treeview(parent_frame, columns=columns, show="tree headings")
        self.admin_topics_tree.heading("#0", text="Kategori", anchor="w")
        self.admin_topics_tree.heading("Konu Adı", text="Konu Adı", anchor="w")
        self.admin_topics_tree.heading("Püf Noktaları Özeti", text="Püf Noktaları Özeti", anchor="w")
        self.admin_topics_tree.heading("Konu Özeti Özeti", text="Konu Özeti Özeti", anchor="w") 
        self.admin_topics_tree.column("#0", width=120)
        self.admin_topics_tree.column("Konu Adı", width=150)
        self.admin_topics_tree.column("Püf Noktaları Özeti", width=250)
        self.admin_topics_tree.column("Konu Özeti Özeti", width=250) 
        self.admin_topics_tree.pack(pady=10, padx=20, fill="both", expand=True)

        scrollbar = ttk.Scrollbar(self.admin_topics_tree, orient="vertical", command=self.admin_topics_tree.yview)
        scrollbar.pack(side="right", fill="y")
        self.admin_topics_tree.configure(yscrollcommand=scrollbar.set)

        button_frame = ttk.Frame(parent_frame)
        button_frame.pack(pady=10)
        ttk.Button(button_frame, text="Konu Ekle", command=self.add_topic_admin).pack(side="left", padx=10, ipadx=10, ipady=5)
        ttk.Button(button_frame, text="Konu Düzenle", command=self.edit_topic_admin).pack(side="left", padx=10, ipadx=10, ipady=5)
        ttk.Button(button_frame, text="Konu Sil", command=self.delete_topic_admin).pack(side="left", padx=10, ipadx=10, ipady=5)
        ttk.Button(button_frame, text="Listeyi Yenile", command=self.populate_admin_topics_list).pack(side="left", padx=10, ipadx=10, ipady=5) 
        ttk.Button(button_frame, text="Ana Menüye Dön", command=self.admin_logout).pack(side="left", padx=10, ipadx=10, ipady=5) 


    def populate_admin_topics_list(self):
        print("DEBUG: Yönetim paneli konu listesi yenileniyor...")
        for item in self.admin_topics_tree.get_children():
            self.admin_topics_tree.delete(item)

        self.topics_data = load_topics_data() 
        print(f"DEBUG: populate_admin_topics_list - Yüklenen topics_data: {self.topics_data}")

        for category, topics in self.topics_data.items():
            category_node = self.admin_topics_tree.insert("", "end", text=category.capitalize(), open=False, iid=category)
            for topic_name, topic_data in topics.items():
                puf_noktalari_ozet = topic_data.get('puf_noktalari', '')
                summary_ozet = topic_data.get('summary', '') 
                
                if len(puf_noktalari_ozet) > 50:
                    puf_noktalari_ozet = puf_noktalari_ozet[:47] + "..."
                if len(summary_ozet) > 50: 
                    summary_ozet = summary_ozet[:47] + "..."
                
                topic_iid = f"{category}|{topic_name}"
                self.admin_topics_tree.insert(category_node, "end", text=topic_name.capitalize(), values=(topic_name.capitalize(), puf_noktalari_ozet, summary_ozet), iid=topic_iid)
                print(f"DEBUG: Yönetim paneli ağacına eklendi: Kategori='{category}', Konu='{topic_name}'")
        print("DEBUG: Yönetim paneli konu listesi yenilendi.")

    def add_topic_admin(self):
        print("DEBUG: Konu ekleme penceresi açılıyor (yeni konu).")
        self.open_edit_topic_window(None, None, None, None) 

    def edit_topic_admin(self):
        print("DEBUG: Konu düzenleme penceresi açılıyor (mevcut konu).")
        selected_item = self.admin_topics_tree.selection()
        if not selected_item:
            messagebox.showwarning("Seçim Yok", "Lütfen düzenlemek istediğiniz bir konu seçin.")
            print("WARNING: Düzenlemek için konu seçilmedi.")
            return

        item_id = selected_item[0]
        parts = item_id.split('|')

        if len(parts) != 2:
            messagebox.showwarning("Uyarı", "Lütfen bir kategori değil, belirli bir konu seçin.")
            print("WARNING: Kategori seçildi, konu bekleniyor.")
            return
        
        category = parts[0]
        topic_name = parts[1]
        
        topic_data = self.topics_data.get(category, {}).get(topic_name, {})
        puf_noktalari = topic_data.get('puf_noktalari', '')
        summary = topic_data.get('summary', '') 
        print(f"DEBUG: Düzenlenecek konu bilgileri: Kategori='{category}', Konu='{topic_name}', Püf Noktaları Uzunluğu={len(puf_noktalari)}, Özet Uzunluğu={len(summary)}")

        self.open_edit_topic_window(category, topic_name, puf_noktalari, summary)

    def open_edit_topic_window(self, original_category, original_topic_name, original_puf_noktalari, original_summary):
        print("DEBUG: open_edit_topic_window çağrıldı.")
        edit_topic_window = tk.Toplevel(self)
        edit_topic_window.title("Konu Ekle/Düzenle")
        edit_topic_window.geometry("800x750") 
        edit_topic_window.transient(self)
        edit_topic_window.grab_set()

        tk.Label(edit_topic_window, text="Konu Ekle/Düzenle", font=("Arial", 20, "bold"), bg="#f0f2f5", fg="#333").pack(pady=20)

        category_frame = ttk.Frame(edit_topic_window)
        category_frame.pack(pady=5)
        tk.Label(category_frame, text="Kategori:", font=("Arial", 12), bg="#f0f2f5").pack(side="left", padx=5)
        edit_topic_category_var = tk.StringVar(edit_topic_window)
        categories = ["tarih", "cografya", "vatandaslik", "genelkultur"]
        edit_topic_category_options = ttk.OptionMenu(category_frame, edit_topic_category_var, categories[0], *categories)
        edit_topic_category_options.pack(side="left", ipadx=5, ipady=5)
        if original_category:
            edit_topic_category_var.set(original_category)
            print(f"DEBUG: open_edit_topic_window - Kategori ayarlandı: {original_category}")

        topic_name_frame = ttk.Frame(edit_topic_window)
        topic_name_frame.pack(pady=5)
        tk.Label(topic_name_frame, text="Konu Adı:", font=("Arial", 12), bg="#f0f2f5").pack(side="left", padx=5)
        edit_topic_name_entry = ttk.Entry(topic_name_frame, width=40, font=("Arial", 12))
        edit_topic_name_entry.pack(side="left", expand=True, fill="x")
        if original_topic_name:
            edit_topic_name_entry.insert(0, original_topic_name)
            print(f"DEBUG: open_edit_topic_window - Konu adı ayarlandı: {original_topic_name}")

        tk.Label(edit_topic_window, text="Püf Noktaları:", font=("Arial", 12), bg="#f0f2f5").pack(pady=5)
        edit_puf_noktalari_text = scrolledtext.ScrolledText(edit_topic_window, wrap=tk.WORD, height=8, font=("Arial", 12))
        edit_puf_noktalari_text.pack(pady=5, padx=20, fill="both", expand=True)
        if original_puf_noktalari:
            edit_puf_noktalari_text.insert(tk.END, original_puf_noktalari)
            print("DEBUG: open_edit_topic_window - Püf noktaları yüklendi.")

        tk.Label(edit_topic_window, text="Konu Özeti:", font=("Arial", 12), bg="#f0f2f5").pack(pady=5)
        edit_summary_text = scrolledtext.ScrolledText(edit_topic_window, wrap=tk.WORD, height=12, font=("Arial", 12)) 
        edit_summary_text.pack(pady=5, padx=20, fill="both", expand=True)
        if original_summary:
            edit_summary_text.insert(tk.END, original_summary)
            print("DEBUG: open_edit_topic_window - Konu özeti yüklendi.")

        ttk.Button(edit_topic_window, text="Özeti AI ile Oluştur", command=lambda: self.generate_summary_with_ai(
            edit_topic_category_var.get(), edit_topic_name_entry.get().strip(), edit_summary_text
        )).pack(pady=10, ipadx=15, ipady=8)


        ttk.Button(edit_topic_window, text="Kaydet", command=lambda: self.save_edited_topic(
            edit_topic_window, original_category, original_topic_name,
            edit_topic_category_var.get(), edit_topic_name_entry.get().strip(),
            edit_puf_noktalari_text.get(1.0, tk.END).strip(),
            edit_summary_text.get(1.0, tk.END).strip() 
        )).pack(pady=20, ipadx=20, ipady=10)
        print("DEBUG: open_edit_topic_window tamamlandı.")

    def generate_summary_with_ai(self, category, topic_name, summary_text_widget):
        print("DEBUG: AI ile özet oluşturma başlatıldı.")
        if not topic_name or not category:
            messagebox.showwarning("Uyarı", "Lütfen önce bir kategori ve konu adı girin.")
            print("WARNING: AI özet için kategori veya konu adı eksik.")
            return

        summary_text_widget.config(state="normal")
        summary_text_widget.delete(1.0, tk.END)
        summary_text_widget.insert(tk.END, "Özet oluşturuluyor... Lütfen bekleyiniz.")
        summary_text_widget.config(state="disabled")
        
        self.loop.call_soon_threadsafe(asyncio.create_task, self._generate_summary_async(category, topic_name, summary_text_widget))
        print("DEBUG: AI özet oluşturma asenkron görevi başlatıldı.")


    async def _generate_summary_async(self, category, topic_name, summary_text_widget):
        print("DEBUG: _generate_summary_async başlatıldı.")
        prompt = (
            f"KPSS {category.capitalize()} kategorisindeki '{topic_name.capitalize()}' konusu için kısa ve öz bir özet oluştur."
            "Önemli kavramlara ve KPSS sınavları için ilgili temel bilgilere odaklan. Özet Türkçe olmalı."
            "Sadece özeti döndür, başka bir metin ekleme."
        )
        print(f"DEBUG: AI prompt: {prompt[:100]}...") 

        try:
            if not API_KEY:
                self.after(0, lambda: messagebox.showerror("API Hatası", "Gemini API anahtarı bulunamadı. Lütfen Canvas ortamınızın API anahtarını sağladığından emin olun."))
                self.after(0, lambda: summary_text_widget.config(state="normal"))
                self.after(0, lambda: summary_text_widget.delete(1.0, tk.END))
                self.after(0, lambda: summary_text_widget.insert(tk.END, "Özet oluşturulamadı: API anahtarı eksik."))
                self.after(0, lambda: summary_text_widget.config(state="disabled"))
                print("ERROR: Gemini API anahtarı eksik.")
                return

            client = httpx.AsyncClient()
            chat_history = []
            chat_history.append({ "role": "user", "parts": [{ "text": prompt }] }) 
            payload = { "contents": chat_history }
            api_url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent?key={API_KEY}"
            print(f"DEBUG: API isteği gönderiliyor: URL={api_url}, Payload={payload}")
            
            response = await client.post(api_url, json=payload, headers={'Content-Type': 'application/json'}) 
            response.raise_for_status() 
            result = response.json()
            print(f"DEBUG: API yanıtı alındı. İlk 200 karakter: {str(result)[:200]}...")

            if result.get('candidates') and len(result['candidates']) > 0 and \
               result['candidates'][0].get('content') and result['candidates'][0]['content'].get('parts') and \
               len(result['candidates'][0]['content']['parts']) > 0:
                generated_summary = result['candidates'][0]['content']['parts'][0]['text']
                self.after(0, lambda: summary_text_widget.config(state="normal"))
                self.after(0, lambda: summary_text_widget.delete(1.0, tk.END))
                self.after(0, lambda: summary_text_widget.insert(tk.END, generated_summary))
                self.after(0, lambda: summary_text_widget.config(state="disabled"))
                print("DEBUG: AI özeti başarıyla oluşturuldu ve metin kutusuna eklendi.")
            else:
                error_message = "Özet oluşturulamadı. API'den geçerli bir yanıt alınamadı."
                if result.get('error'):
                    error_message += f" Hata: {result['error'].get('message', 'Bilinmeyen hata')}"
                self.after(0, lambda: messagebox.showerror("API Hatası", error_message))
                self.after(0, lambda: summary_text_widget.config(state="normal"))
                self.after(0, lambda: summary_text_widget.delete(1.0, tk.END))
                self.after(0, lambda: summary_text_widget.insert(tk.END, error_message))
                self.after(0, lambda: summary_text_widget.config(state="disabled"))
                print(f"ERROR: API'den beklenen yanıt gelmedi: {error_message}")

        except httpx.RequestError as exc:
            self.after(0, lambda: messagebox.showerror("API Hatası", f"API isteği sırasında bir ağ hatası oluştu: {exc}"))
            self.after(0, lambda: summary_text_widget.config(state="normal"))
            self.after(0, lambda: summary_text_widget.delete(1.0, tk.END))
            self.after(0, lambda: summary_text_widget.insert(tk.END, "Özet oluşturulamadı: Ağ hatası veya bağlantı sorunu."))
            self.after(0, lambda: summary_text_widget.config(state="disabled"))
            print(f"ERROR: HTTP isteği hatası: {exc}")
        except httpx.HTTPStatusError as exc:
            self.after(0, lambda: messagebox.showerror("API Hatası", f"API yanıtı bir hata durumu döndürdü: {exc.response.status_code} - {exc.response.text}"))
            self.after(0, lambda: summary_text_widget.config(state="normal"))
            self.after(0, lambda: summary_text_widget.delete(1.0, tk.END))
            self.after(0, lambda: summary_text_widget.insert(tk.END, f"Özet oluşturulamadı: Sunucu hatası ({exc.response.status_code})."))
            self.after(0, lambda: summary_text_widget.config(state="disabled"))
            print(f"ERROR: HTTP durum kodu hatası: {exc.response.status_code} - {exc.response.text}")
        except json.JSONDecodeError:
            self.after(0, lambda: messagebox.showerror("API Hatası", "API'den gelen yanıt geçersiz JSON formatında."))
            self.after(0, lambda: summary_text_widget.config(state="normal"))
            self.after(0, lambda: summary_text_widget.delete(1.0, tk.END))
            self.after(0, lambda: summary_text_widget.insert(tk.END, "Özet oluşturulamadı: Geçersiz API yanıtı."))
            self.after(0, lambda: summary_text_widget.config(state="disabled"))
            print("ERROR: API yanıtı geçersiz JSON formatında.")
        except Exception as e:
            self.after(0, lambda: messagebox.showerror("Hata", f"Özet oluşturulurken beklenmeyen bir hata oluştu: {e}"))
            self.after(0, lambda: summary_text_widget.config(state="normal"))
            self.after(0, lambda: summary_text_widget.delete(1.0, tk.END))
            self.after(0, lambda: summary_text_widget.insert(tk.END, "Özet oluşturulamadı: Beklenmeyen bir hata."))
            self.after(0, lambda: summary_text_widget.config(state="disabled"))
            print(f"ERROR: Özet oluşturulurken beklenmeyen bir hata oluştu: {e}")
        finally:
            if 'client' in locals() and not client.is_closed:
                await client.aclose()
                print("DEBUG: HTTP istemcisi kapatıldı.")


    def save_edited_topic(self, window, old_category, old_topic_name, new_category, new_topic_name, new_puf_noktalari, new_summary):
        print("DEBUG: save_edited_topic başlatıldı.")
        print(f"DEBUG: Eski Kategori: {old_category}, Eski Konu: {old_topic_name}")
        print(f"DEBUG: Yeni Kategori: {new_category}, Yeni Konu: {new_topic_name}")
        if not new_topic_name:
            messagebox.showerror("Hata", "Konu adı boş bırakılamaz.")
            print("ERROR: Konu adı boş bırakıldı.")
            return

        new_category_lower = new_category.lower()
        new_topic_name_lower = new_topic_name.lower()
        old_category_lower = old_category.lower() if old_category else None
        old_topic_name_lower = old_topic_name.lower() if old_topic_name else None

        print(f"DEBUG: Lowercase - Eski Kategori: {old_category_lower}, Eski Konu: {old_topic_name_lower}")
        print(f"DEBUG: Lowercase - Yeni Kategori: {new_category_lower}, Yeni Konu: {new_topic_name_lower}")

        if (not old_topic_name_lower or (old_category_lower != new_category_lower or old_topic_name_lower != new_topic_name_lower)) and \
           new_category_lower in self.topics_data and new_topic_name_lower in self.topics_data[new_category_lower]:
            messagebox.showerror("Hata", f"'{new_topic_name}' konusu '{new_category}' kategorisinde zaten mevcut.")
            print(f"ERROR: Konu zaten mevcut: '{new_topic_name}' in '{new_category}'")
            return
        
        if old_category_lower and old_topic_name_lower:
            if old_category_lower != new_category_lower or old_topic_name_lower != new_topic_name_lower:
                if old_category_lower in self.topics_data and old_topic_name_lower in self.topics_data[old_category_lower]:
                    del self.topics_data[old_category_lower][old_topic_name_lower]
                    if not self.topics_data[old_category_lower]:
                        del self.topics_data[old_category_lower]
                    print(f"DEBUG: Eski konu silindi: Kategori='{old_category_lower}', Konu='{old_topic_name_lower}'")

        if new_category_lower not in self.topics_data:
            self.topics_data[new_category_lower] = {}
            print(f"DEBUG: Yeni kategori oluşturuldu (topics_data): {new_category_lower}")
        
        self.topics_data[new_category_lower][new_topic_name_lower] = {
            'puf_noktalari': new_puf_noktalari,
            'summary': new_summary 
        }
        print(f"DEBUG: topics_data güncellendi: {self.topics_data}")
        
        save_topics_data(self.topics_data)
        messagebox.showinfo("Başarılı", "Konu başarıyla kaydedildi!")
        window.destroy()
        self.populate_admin_topics_list() 
        self.populate_topics_tree() 
        print("DEBUG: save_edited_topic tamamlandı.")

    def delete_topic_admin(self):
        print("DEBUG: Konu silme başlatıldı.")
        selected_item = self.admin_topics_tree.selection()
        if not selected_item:
            messagebox.showwarning("Seçim Yok", "Lütfen silmek istediğiniz bir konu seçin.")
            print("WARNING: Silmek için konu seçilmedi.")
            return

        item_id = selected_item[0]
        parts = item_id.split('|')

        if len(parts) != 2:
            messagebox.showwarning("Uyarı", "Lütfen bir kategori değil, belirli bir konu seçin.")
            print("WARNING: Kategori seçildi, konu bekleniyor.")
            return

        category = parts[0]
        topic_name = parts[1]
        print(f"DEBUG: Silinecek konu: Kategori='{category}', Konu='{topic_name}'")

        if messagebox.askyesno("Konuyu Sil", f"'{topic_name.capitalize()}' konusunu '{category.capitalize()}' kategorisinden silmek istediğinizden emin misiniz? Bu işlem, ilgili püf noktalarını ve özeti de silecektir."):
            if category in self.topics_data and topic_name in self.topics_data[category]:
                del self.topics_data[category][topic_name]
                if not self.topics_data[category]:
                    del self.topics_data[category]
                print(f"DEBUG: Konu '{topic_name}' (Kategori '{category}') topics_data'dan silindi. Güncel topics_data: {self.topics_data}")
                
                save_topics_data(self.topics_data)
                messagebox.showinfo("Başarılı", "Konu başarıyla silindi.")
                self.populate_admin_topics_list() 
                self.populate_topics_tree() 
                print("DEBUG: Konu başarıyla silindi ve listeler yenilendi.")
            else:
                messagebox.showerror("Hata", "Silinecek konu bulunamadı.")
                print("ERROR: Silinecek konu topics_data içinde bulunamadı.")
        else:
            messagebox.showinfo("İptal Edildi", "Konu silme işlemi iptal edildi.")
            print("DEBUG: Konu silme işlemi iptal edildi.")

    # YENİ: Önemli İnsanlar bölümü oluşturma
    def create_important_people_frame(self):
        self.important_people_frame = ttk.Frame(self)
        self.frames["important_people"] = self.important_people_frame

        tk.Label(self.important_people_frame, text="Önemli İnsanlar", font=("Arial", 24, "bold"), bg="#f0f2f5", fg="#333").pack(pady=30)

        columns = ("Adı Soyadı", "Doğum Tarihi", "Dönem", "Özellik Özeti")
        self.important_people_tree = ttk.Treeview(self.important_people_frame, columns=columns, show="headings")
        self.important_people_tree.pack(pady=10, padx=20, fill="both", expand=True)

        for col in columns:
            self.important_people_tree.heading(col, text=col, anchor="w")
            self.important_people_tree.column(col, width=150, anchor="w")
        self.important_people_tree.column("Özellik Özeti", width=250)

        scrollbar = ttk.Scrollbar(self.important_people_frame, orient="vertical", command=self.important_people_tree.yview)
        scrollbar.pack(side="right", fill="y")
        self.important_people_tree.configure(yscrollcommand=scrollbar.set)

        self.important_people_tree.bind("<<TreeviewSelect>>", self.display_person_details)

        # Ayrıntı gösterme alanları kaldırıldı, artık pop-up pencerede gösterilecek
        # details_frame = ttk.Frame(self.important_people_frame)
        # details_frame.pack(pady=10, padx=20, fill="x")

        # tk.Label(details_frame, text="Biyografi:", font=("Arial", 14, "bold"), bg="#f0f2f5", fg="#333").pack(anchor="w", pady=(10, 0))
        # self.person_bio_text = scrolledtext.ScrolledText(details_frame, wrap=tk.WORD, height=8, font=("Arial", 12), state="disabled", bg="#e0e6ed", fg="#333")
        # self.person_bio_text.pack(pady=(0, 10), fill="x")

        # tk.Label(details_frame, text="Özellik/Katkı:", font=("Arial", 14, "bold"), bg="#f0f2f5", fg="#333").pack(anchor="w", pady=(10, 0))
        # self.person_feature_text = scrolledtext.ScrolledText(details_frame, wrap=tk.WORD, height=6, font=("Arial", 12), state="disabled", bg="#e0e6ed", fg="#333")
        # self.person_feature_text.pack(pady=(0, 10), fill="x")


        button_frame = ttk.Frame(self.important_people_frame)
        button_frame.pack(pady=10)
        ttk.Button(button_frame, text="Kişi Ekle", command=self.add_person_admin).pack(side="left", padx=10, ipadx=10, ipady=5)
        ttk.Button(button_frame, text="Kişi Düzenle", command=self.edit_person_admin).pack(side="left", padx=10, ipadx=10, ipady=5)
        ttk.Button(button_frame, text="Kişi Sil", command=self.delete_person_admin).pack(side="left", padx=10, ipadx=10, ipady=5)
        ttk.Button(self.important_people_frame, text="Ana Menüye Dön", command=lambda: self.show_frame(self.main_menu_frame)).pack(pady=20, ipadx=20, ipady=10)

    # YENİ: Önemli İnsanlar listesini doldurma
    def populate_important_people_tree(self):
        print("DEBUG: Önemli İnsanlar ağacı yenileniyor...")
        for item in self.important_people_tree.get_children():
            self.important_people_tree.delete(item)

        self.important_people = load_important_people()
        
        for person in self.important_people:
            feature_summary = person.get('feature', '')
            if len(feature_summary) > 50:
                feature_summary = feature_summary[:47] + "..."

            self.important_people_tree.insert("", "end", values=(
                person.get('name_surname', 'Bilinmiyor'),
                person.get('birth_date', 'Bilinmiyor'),
                person.get('era', 'Bilinmiyor'),
                feature_summary
            ), iid=person.get('name_surname')) # Benzersiz ID olarak adı soyadı kullanılabilir, geliştirilebilir
        print("DEBUG: Önemli İnsanlar ağacı yenilendi.")
        
        # Detay alanlarını temizle (artık ana ekranda yoklar)
        # self.person_bio_text.config(state="normal")
        # self.person_bio_text.delete(1.0, tk.END)
        # self.person_bio_text.insert(tk.END, "Lütfen biyografisini görmek için bir kişi seçin.")
        # self.person_bio_text.config(state="disabled")

        # self.person_feature_text.config(state="normal")
        # self.person_feature_text.delete(1.0, tk.END)
        # self.person_feature_text.insert(tk.END, "Lütfen özelliğini görmek için bir kişi seçin.")
        # self.person_feature_text.config(state="disabled")


    # YENİ: Seçilen kişinin detaylarını ayrı bir pencerede görüntüleme
    def display_person_details(self, event=None):
        print("DEBUG: Kişi detayları görüntüleniyor (pop-up).")
        selected_item = self.important_people_tree.selection()
        
        if not selected_item:
            # messagebox.showwarning("Seçim Yok", "Lütfen detaylarını görmek için bir kişi seçin.") # Bu uyarıyı kaldırdık, çünkü tıklama boş yere de olabilir
            print("DEBUG: Kişi seçilmedi.")
            return

        item_id = selected_item[0]
        selected_person = next((p for p in self.important_people if p.get('name_surname') == item_id), None)

        if selected_person:
            self.open_person_detail_window(selected_person)
        else:
            messagebox.showerror("Hata", "Seçilen kişi bilgisi bulunamadı.")
            print("ERROR: Seçilen kişi bilgisi bulunamadı.")
        print("DEBUG: Kişi detayları görüntüleme tamamlandı (pop-up).")

    # YENİ: Kişi detaylarını gösteren ayrı pencere
    def open_person_detail_window(self, person_data):
        detail_window = tk.Toplevel(self)
        detail_window.title(f"{person_data.get('name_surname', 'Bilinmeyen Kişi')} Detayları")
        detail_window.geometry("800x700")
        detail_window.transient(self)
        detail_window.grab_set()
        detail_window.configure(bg="#f0f2f5")

        tk.Label(detail_window, text=person_data.get('name_surname', 'Bilinmiyor'), font=("Arial", 24, "bold"), bg="#f0f2f5", fg="#333").pack(pady=20)
        
        info_frame = ttk.Frame(detail_window)
        info_frame.pack(pady=10, padx=20, fill="x")
        tk.Label(info_frame, text=f"Doğum Tarihi: {person_data.get('birth_date', 'Bilinmiyor')}", font=("Arial", 12), bg="#f0f2f5").pack(anchor="w")
        tk.Label(info_frame, text=f"Dönem: {person_data.get('era', 'Bilinmiyor')}", font=("Arial", 12), bg="#f0f2f5").pack(anchor="w")

        tk.Label(detail_window, text="Biyografi:", font=("Arial", 14, "bold"), bg="#f0f2f5", fg="#333").pack(anchor="w", pady=(10, 0), padx=20)
        bio_text_widget = scrolledtext.ScrolledText(detail_window, wrap=tk.WORD, height=10, font=("Arial", 12), state="disabled", bg="#e0e6ed", fg="#333")
        bio_text_widget.pack(pady=(0, 10), padx=20, fill="both", expand=True)
        bio_text_widget.config(state="normal")
        bio_text_widget.insert(tk.END, person_data.get('biography', 'Biyografi bulunmamaktadır.'))
        bio_text_widget.config(state="disabled")

        tk.Label(detail_window, text="Özellik/Katkı:", font=("Arial", 14, "bold"), bg="#f0f2f5", fg="#333").pack(anchor="w", pady=(10, 0), padx=20)
        feature_text_widget = scrolledtext.ScrolledText(detail_window, wrap=tk.WORD, height=8, font=("Arial", 12), state="disabled", bg="#e0e6ed", fg="#333")
        feature_text_widget.pack(pady=(0, 10), padx=20, fill="both", expand=True)
        feature_text_widget.config(state="normal")
        feature_text_widget.insert(tk.END, person_data.get('feature', 'Özellik/Katkı bulunmamaktadır.'))
        feature_text_widget.config(state="disabled")

        ttk.Button(detail_window, text="Kapat", command=detail_window.destroy).pack(pady=20, ipadx=20, ipady=10)


    # YENİ: Kişi ekleme penceresini açma
    def add_person_admin(self):
        print("DEBUG: Kişi ekleme penceresi açılıyor (yeni kişi).")
        self.open_edit_person_window(None)

    # YENİ: Kişi düzenleme penceresini açma
    def edit_person_admin(self):
        print("DEBUG: Kişi düzenleme penceresi açılıyor (mevcut kişi).")
        selected_items = self.important_people_tree.selection()
        if not selected_items:
            messagebox.showwarning("Seçim Yok", "Lütfen düzenlemek istediğiniz bir kişi seçin.")
            return
        if len(selected_items) > 1:
            messagebox.showwarning("Uyarı", "Lütfen aynı anda sadece bir kişiyi düzenleyin.")
            return

        item_id = selected_items[0]
        selected_person = next((p for p in self.important_people if p.get('name_surname') == item_id), None)

        if selected_person:
            self.open_edit_person_window(selected_person)
        else:
            messagebox.showerror("Hata", "Seçilen kişi bilgisi bulunamadı.")
            print("ERROR: Seçilen kişi bilgisi bulunamadı.")

    # YENİ: Kişi ekleme/düzenleme penceresi
    def open_edit_person_window(self, person_data=None):
        edit_person_window = tk.Toplevel(self)
        edit_person_window.title("Kişi Ekle/Düzenle")
        edit_person_window.geometry("700x700")
        edit_person_window.transient(self)
        edit_person_window.grab_set()

        tk.Label(edit_person_window, text="Kişi Ekle/Düzenle", font=("Arial", 20, "bold"), bg="#f0f2f5", fg="#333").pack(pady=20)

        # Adı Soyadı
        name_frame = ttk.Frame(edit_person_window)
        name_frame.pack(pady=5, fill="x", padx=20)
        tk.Label(name_frame, text="Adı Soyadı:", font=("Arial", 12), bg="#f0f2f5").pack(side="left", padx=5)
        name_entry = ttk.Entry(name_frame, width=50, font=("Arial", 12))
        name_entry.pack(side="left", expand=True, fill="x")

        # Doğum Tarihi
        birth_date_frame = ttk.Frame(edit_person_window)
        birth_date_frame.pack(pady=5, fill="x", padx=20)
        tk.Label(birth_date_frame, text="Doğum Tarihi:", font=("Arial", 12), bg="#f0f2f5").pack(side="left", padx=5)
        birth_date_entry = ttk.Entry(birth_date_frame, width=50, font=("Arial", 12))
        birth_date_entry.pack(side="left", expand=True, fill="x")

        # Dönem
        era_frame = ttk.Frame(edit_person_window)
        era_frame.pack(pady=5, fill="x", padx=20)
        tk.Label(era_frame, text="Dönem:", font=("Arial", 12), bg="#f0f2f5").pack(side="left", padx=5)
        era_entry = ttk.Entry(era_frame, width=50, font=("Arial", 12))
        era_entry.pack(side="left", expand=True, fill="x")

        # Biyografi
        tk.Label(edit_person_window, text="Biyografi:", font=("Arial", 12), bg="#f0f2f5").pack(pady=5, anchor="w", padx=20)
        bio_text = scrolledtext.ScrolledText(edit_person_window, wrap=tk.WORD, height=10, font=("Arial", 12))
        bio_text.pack(pady=5, padx=20, fill="both", expand=True)

        # Özellik/Katkı
        tk.Label(edit_person_window, text="Özellik/Katkı:", font=("Arial", 12), bg="#f0f2f5").pack(pady=5, anchor="w", padx=20)
        feature_text = scrolledtext.ScrolledText(edit_person_window, wrap=tk.WORD, height=7, font=("Arial", 12))
        feature_text.pack(pady=5, padx=20, fill="both", expand=True)

        if person_data: # Düzenleme modu
            name_entry.insert(0, person_data.get('name_surname', ''))
            birth_date_entry.insert(0, person_data.get('birth_date', ''))
            era_entry.insert(0, person_data.get('era', ''))
            bio_text.insert(tk.END, person_data.get('biography', ''))
            feature_text.insert(tk.END, person_data.get('feature', ''))
            # Adı Soyadı değiştirilemez olmalı (ID olarak kullanıldığı için)
            name_entry.config(state="disabled")
        else: # Ekleme modu
            name_entry.config(state="normal")

        ttk.Button(edit_person_window, text="Kaydet", command=lambda: self.save_edited_person(
            edit_person_window, person_data, # person_data None ise yeni ekleme, dolu ise düzenleme
            name_entry.get().strip(),
            birth_date_entry.get().strip(),
            era_entry.get().strip(),
            bio_text.get(1.0, tk.END).strip(),
            feature_text.get(1.0, tk.END).strip()
        )).pack(pady=20, ipadx=20, ipady=10)

    # YENİ: Kişi bilgilerini kaydetme/güncelleme
    def save_edited_person(self, window, original_person_data, name_surname, birth_date, era, biography, feature):
        print("DEBUG: Kişi bilgileri kaydediliyor...")
        if not name_surname:
            messagebox.showerror("Hata", "Adı Soyadı boş bırakılamaz.")
            print("ERROR: Kişi adı soyadı boş bırakıldı.")
            return

        new_person_data = {
            "name_surname": name_surname,
            "birth_date": birth_date,
            "era": era,
            "biography": biography,
            "feature": feature
        }

        if original_person_data: # Mevcut kişiyi düzenle
            # Orijinal veriyi listeden bul ve güncelle
            for i, person in enumerate(self.important_people):
                if person is original_person_data:
                    self.important_people[i] = new_person_data
                    print(f"DEBUG: Kişi güncellendi: {name_surname}")
                    break
        else: # Yeni kişi ekle
            # Benzersizlik kontrolü (adı soyadı üzerinden)
            if any(p.get('name_surname') == name_surname for p in self.important_people):
                messagebox.showerror("Hata", f"'{name_surname}' zaten mevcut. Lütfen farklı bir isim girin.")
                print(f"ERROR: Kişi ekleme: '{name_surname}' zaten mevcut.")
                return
            self.important_people.append(new_person_data)
            print(f"DEBUG: Yeni kişi eklendi: {name_surname}")

        save_important_people(self.important_people)
        messagebox.showinfo("Başarılı", "Kişi bilgileri başarıyla kaydedildi!")
        window.destroy()
        self.populate_important_people_tree() # Listeyi yenile
        print("DEBUG: Kişi bilgileri kaydedildi ve liste yenilendi.")

    # YENİ: Kişi silme
    def delete_person_admin(self):
        print("DEBUG: Kişi silme başlatıldı.")
        selected_items = self.important_people_tree.selection()
        if not selected_items:
            messagebox.showwarning("Seçim Yok", "Lütfen silmek istediğiniz bir kişi seçin.")
            print("WARNING: Silmek için kişi seçilmedi.")
            return

        item_id = selected_items[0]
        person_name_to_delete = item_id # Treeview'da iid olarak adı soyadı kullanıldı

        if messagebox.askyesno("Kişiyi Sil", f"'{person_name_to_delete}' kişisini silmek istediğinizden emin misiniz?"):
            self.important_people[:] = [p for p in self.important_people if p.get('name_surname') != person_name_to_delete]
            save_important_people(self.important_people)
            messagebox.showinfo("Başarılı", "Kişi başarıyla silindi.")
            self.populate_important_people_tree()
            print(f"DEBUG: Kişi '{person_name_to_delete}' silindi ve liste yenilendi.")
        else:
            messagebox.showinfo("İptal Edildi", "Kişi silme işlemi iptal edildi.")
            print("DEBUG: Kişi silme işlemi iptal edildi.")


if __name__ == "__main__":
    # Veri dizinlerini oluştur
    if not os.path.exists(DATA_DIR):
        os.makedirs(DATA_DIR)
        print(f"DEBUG: '{DATA_DIR}' dizini oluşturuldu.")
    
    # Sabit testler dizinini oluştur
    if not os.path.exists(FIXED_TESTS_DIR):
        os.makedirs(FIXED_TESTS_DIR)
        print(f"DEBUG: '{FIXED_TESTS_DIR}' dizini oluşturuldu.")

    # Kategori bazlı soru dosyalarını kontrol et ve oluştur
    categories = ["tarih", "cografya", "vatandaslik", "genelkultur"]
    all_known_difficulties = ["kolay", "orta", "zor", "ösym sordu"]
    for category in categories:
        file_path = os.path.join(DATA_DIR, f"{category}_sorulari.json")
        if not os.path.exists(file_path):
            initial_data = {category: {diff: [] for diff in all_known_difficulties}}
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(initial_data, f, ensure_ascii=False, indent=4)
            print(f"DEBUG: '{file_path}' dosyası boş olarak oluşturuldu.")
    
    # Konu verileri dosyasını kontrol et ve oluştur
    if not os.path.exists(TOPICS_DATA_FILE):
        with open(TOPICS_DATA_FILE, 'w', encoding='utf-8') as f:
            json.dump({}, f, ensure_ascii=False, indent=4)
        print(f"DEBUG: '{TOPICS_DATA_FILE}' dosyası boş olarak oluşturuldu.")

    # YENİ: Önemli İnsanlar veri dosyasını kontrol et ve oluştur
    if not os.path.exists(IMPORTANT_PEOPLE_FILE):
        with open(IMPORTANT_PEOPLE_FILE, 'w', encoding='utf-8') as f:
            json.dump([], f, ensure_ascii=False, indent=4)
        print(f"DEBUG: '{IMPORTANT_PEOPLE_FILE}' dosyası boş olarak oluşturuldu.")

    app = QuizApp()
    app.mainloop()

