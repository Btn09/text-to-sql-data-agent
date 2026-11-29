"""Modelin ürettiği SQL çalıştırılmadan önce denetleniyor. Bağlantı zaten salt okunur; bu katman ikinci savunma
hattı ve kullanıcıya anlaşılır bir hata mesajı vermek için."""
import sqlglot
from sqlglot import exp

YASAK = (exp.Insert, exp.Update, exp.Delete, exp.Drop, exp.Create, exp.Alter, exp.Command, exp.Pragma, exp.Attach)
EN_FAZLA_SATIR = 1000


class GuvenlikHatasi(ValueError):
    pass


def denetle(sql):
    """Tek bir SELECT (WITH dahil) sorgusu değilse hata verir; sonuç sınırlanmış SQL'i döndürür."""
    try:
        ifadeler = [i for i in sqlglot.parse(sql, read="sqlite") if i is not None]
    except sqlglot.errors.ParseError as e:
        raise GuvenlikHatasi(f"SQL çözümlenemedi: {e}") from None
    if len(ifadeler) != 1:
        raise GuvenlikHatasi("Tek seferde yalnızca bir sorgu çalıştırılabilir")
    ifade = ifadeler[0]
    if not isinstance(ifade, (exp.Select, exp.Union, exp.Intersect, exp.Except)) or any(ifade.find_all(*YASAK)):
        raise GuvenlikHatasi("Yalnızca okuma (SELECT) sorgularına izin veriliyor")
    # Çok büyük sonuçlar belleği doldurmasın
    return f"SELECT * FROM ({sql.strip().rstrip(';')}) LIMIT {EN_FAZLA_SATIR}"
