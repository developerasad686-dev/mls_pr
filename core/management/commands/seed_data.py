from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils.crypto import get_random_string

from blp_engine.policy import COMPARTMENTS
from core.models import AuditLog, Compartment, Document, Report, Subject


class Command(BaseCommand):
    help = "Seed demo compartments, 4 military profiles, documents and reports."

    def add_arguments(self, parser):
        parser.add_argument(
            "--if-empty",
            action="store_true",
            help="Skip seeding if the database already contains project data.",
        )

    def handle(self, *args, **options):
        User = get_user_model()
        models = (User, AuditLog, Report, Document, Subject, Compartment)
        if options["if_empty"] and any(model.objects.exists() for model in models):
            self.stdout.write(
                self.style.WARNING("Seed skipped: the database already contains data.")
            )
            return

        for m in (AuditLog, Report, Document, Subject, Compartment):
            m.objects.all().delete()
        User.objects.all().delete()
        admin_password = get_random_string(32)
        User.objects.create_superuser("admin", password=admin_password)
        C = {n: Compartment.objects.create(name=n) for n in COMPARTMENTS}
        demo_passwords = {}

        def subj(name, rank, level, comps, trusted=False):
            username = name.split()[-1].lower()
            password = get_random_string(32)
            user = User.objects.create_user(username, password=password)
            demo_passwords[username] = password
            s = Subject.objects.create(name=name, rank=rank, level=level, is_trusted_officer=trusted,
                                       user=user, status="APPROVED")
            s.compartments.set([C[c] for c in comps])
            return s

        valiyev = subj("Oddiy askar Valiyev", "Oddiy askar", 0, ["Logistika"])
        karimov = subj("Leytenant Karimov", "Leytenant", 1, ["Logistika", "Artilleriya"])
        sobirov = subj("Mayor Sobirov", "Mayor", 2, ["Razvedka", "Kiber", "Operativ"])
        alimov = subj("General-mayor Alimov", "General-mayor", 3, COMPARTMENTS, True)

        def doc(title, level, comps, *lines):
            d = Document.objects.create(title=title, content="\n".join(lines), level=level, author=alimov)
            d.compartments.set([C[c] for c in comps])

        doc("Garnizon ichki tartib qoidalari", 0, [],
            "1. Kunlik tartib soat 06:00 da ko'tarilish bilan boshlanadi.",
            "2. Xizmat guvohnomasisiz hududga kirish taqiqlanadi.",
            "3. Aloqa vositalaridan foydalanish tartibi buyruq bilan belgilanadi.")
        doc("Choraklik oziq-ovqat ta'minoti rejasi", 0, ["Logistika"],
            "1. Oylik ehtiyoj: 12 tonna quruq mahsulot va 4 tonna yangi mahsulot.",
            "2. Yetkazib berish: har haftaning dushanba va payshanba kunlari.")
        doc("Ehtiyot qismlar va yoqilg'i zaxirasi hisoboti", 1, ["Logistika"],
            "1. Yoqilg'i zaxirasi: 18 kunlik me'yor.",
            "2. Ehtiyot qismlar tanqisligi: 7 pozitsiya bo'yicha buyurtma berilgan.")
        doc("Artilleriya o'q-dori sarfi me'yorlari", 1, ["Logistika", "Artilleriya"],
            "1. O'quv otish uchun yillik me'yor tasdiqlangan.",
            "2. Ombor zaxirasi me'yorning 140% ini tashkil etadi.")
        doc("Chegara hududi bo'yicha razvedka axboroti", 2, ["Razvedka"],
            "1. Kuzatuv postlari ma'lumotiga ko'ra faollik 12% ga oshgan.",
            "2. Asosiy kuzatuv yo'nalishi: shimoliy-sharqiy sektor.",
            "3. Manba ishonchliligi: yuqori.")
        doc("Kiber hodisalarga qarshi harakat rejasi", 2, ["Kiber", "Operativ"],
            "1. Hodisa aniqlanganda 15 daqiqa ichida izolyatsiya qilinadi.",
            "2. Zaxira aloqa kanali: ichki shifrlangan tarmoq.")
        doc("Birlashgan razvedka-kiber tahlil (4-chorak)", 2, ["Razvedka", "Kiber", "Operativ"],
            "1. Tashqi skanerlash urinishlari soni 3 baravar oshgan.",
            "2. Tavsiya: monitoring postlarini 24/7 rejimga o'tkazish.")
        doc("Operativ harakat rejasi «Qalqon»", 3, ["Operativ", "Razvedka", "Artilleriya"],
            "1. Bosqichlar: tayyorgarlik, joylashtirish, nazorat.",
            "2. Kuchlar joylashuvi: 3-brigada, 2-artilleriya diviziyoni.",
            "3. Aloqa chastotalari: faqat maxsus shifr bilan.")
        doc("Strategik mudofaa kontseptsiyasi", 3, COMPARTMENTS,
            "1. Umumiy maqsad: hududiy yaxlitlikni barqaror himoya qilish.",
            "2. Zaxira bazalari koordinatalari: [maxfiy ilova №4].",
            "3. Kiber mudofaa markazi joylashuvi: [maxfiy ilova №7].",
            "4. Fuqarolik-harbiy hamkorlik tamoyillari ochiq e'lon qilinadi.")

        def rep(author, kind, title, body, level, comps):
            r = Report.objects.create(author=author, kind=kind, title=title, body=body, level=level)
            r.compartments.set([C[c] for c in comps])

        rep(valiyev, "RAPORT", "Ombor holati to'g'risida", "Ombor №2 da yoqilg'i qoldig'i me'yordan past.", 1, ["Logistika"])
        rep(karimov, "RAPORT", "Batareya o'q-dori holati", "1-batareya o'q-dori zaxirasi to'liq, tekshiruv yakunlandi.", 3, ["Logistika", "Artilleriya"])
        rep(alimov, "BUYRUQ", "72 soatlik tayyorgarlik", "Barcha bo'linmalar 72 soat ichida tayyorgarlikni yakunlasin.", 3, COMPARTMENTS)

        self.stdout.write(self.style.SUCCESS(
            "Seed yakunlandi: 4 profil, 9 hujjat, 3 xabar.\n"
            f"Admin: admin / {admin_password}\n"
            "Demo: " + ", ".join(
                f"{username} / {password}" for username, password in demo_passwords.items()
            )))
