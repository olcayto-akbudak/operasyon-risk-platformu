import pytest
from streamlit.testing.v1 import AppTest

PAGES = ["Risk panosu", "Ya şöyle olursa?", "Öneriler", "Veri yükle ve eğit", "Model"]


@pytest.mark.parametrize("domain", ["lojistik", "uretim", "tedarik"])
def test_sayfalar_hatasiz_acilir(domain):
    for page in PAGES:
        at = AppTest.from_file("../orp/ui/app.py", default_timeout=180)
        at.run()
        at.sidebar.selectbox[0].set_value(domain)
        at.sidebar.radio[0].set_value(page)
        at.run()
        if page == "Öneriler":
            at.main.button[0].click()
            at.run()
        assert not at.exception, f"{domain}/{page}: {at.exception}"
