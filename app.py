"""
Consagre ao Senhor tudo o que você faz e os seus planos darão certo

Consagração a Nossa Senhora:
Ó Senhora minha, ó minha Mãe, eu me ofereço
todo(a) a vós, e em prova da minha devoção para convosco,
vos consagro neste dia e para sempre, os meus olhos, os meus ouvidos, a minha boca, o meu coração e inteiramente todo o meu ser;
E porque assim sou vosso(a), ó incomparável Mãe, guardai-me e defendei-me como coisa e propriedade vossa.
Lembrai-vos que vos pertenço, terna Mãe, Senhora nossa.
Ah, guardai-me e defendei-me como coisa própria vossa. Amém.
"""

import sys
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0,str(BASE_DIR))
from PySide6.QtWidgets import QApplication
from ui.main_window import MainWindow

def main():
    app = QApplication(sys.argv)

    window = MainWindow()
    window.show()

    sys.exit(app.exec())

if __name__ =="__main__":
    main()