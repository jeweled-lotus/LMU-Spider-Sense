# GPL-3.0-or-later
from PySide6.QtWidgets import QDialog,QVBoxLayout,QHBoxLayout,QLabel,QPushButton
from PySide6.QtGui import QDesktopServices,QPainter,QPainterPath,QPen,QColor
from PySide6.QtCore import QUrl,Qt
from spider_icon import NAVY,RED

VERSION = "2.0.1"

LINKS=(
    ("GitHub    /    jeweled-lotus","https://github.com/jeweled-lotus"),
    ("Bilibili    /    2736068","https://space.bilibili.com/2736068"),
    ("YouTube    /    @jeweled-lotus","https://www.youtube.com/@jeweled-lotus"),
    ("TinyPedal    /    2.54.0","https://github.com/TinyPedal/TinyPedal"),
)


class ExternalLink(QPushButton):
    def __init__(self,name,url):
        super().__init__(name)
        self.setAutoDefault(False)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(url)
        self.clicked.connect(lambda:QDesktopServices.openUrl(QUrl(url)))

    def paintEvent(self,event):
        super().paintEvent(event)
        p=QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.translate(self.width()-33,self.height()/2-9)
        p.setPen(QPen(QColor("#ffffff" if self.underMouse() else "#b5c9ff"),
                      1.65,Qt.SolidLine,Qt.RoundCap,Qt.RoundJoin))
        path=QPainterPath()
        path.moveTo(7,3.5)
        path.lineTo(2,3.5)
        path.lineTo(2,16)
        path.lineTo(14.5,16)
        path.lineTo(14.5,11)
        path.moveTo(8,10)
        path.lineTo(16,2)
        path.moveTo(10.5,2)
        path.lineTo(16,2)
        path.lineTo(16,7.5)
        p.drawPath(path)
        p.end()


class About(QDialog):
    def __init__(self,zh,icon):
        super().__init__()
        self.setWindowIcon(icon)
        self.setWindowFlag(Qt.WindowContextHelpButtonHint,False)
        self.setStyleSheet("""
            QDialog {background:navyBase}
            QLabel {color:#b5c4e4;font-size:13px}
            QLabel#title {color:white;font-size:23px;font-weight:600}
            QLabel#credit {color:#f5f7ff;font-size:15px;font-weight:600}
            QLabel#license {color:#91a5d4;font-size:12px}
            QPushButton {background:#0d1a48;color:#f7f9ff;border:1px solid #243667;
                         border-radius:8px;text-align:left;font-size:14px;padding:12px 44px 12px 15px}
            QPushButton:hover,QPushButton:focus {background:#172959;border-color:accentRed}
            QPushButton:pressed {background:#223872}
        """.replace("navyBase",NAVY).replace("accentRed",RED))
        layout=QVBoxLayout(self)
        layout.setContentsMargins(24,23,24,19)
        layout.setSpacing(8)
        header=QHBoxLayout()
        header.setSpacing(12)
        logo=QLabel()
        logo.setPixmap(icon.pixmap(56,56))
        header.addWidget(logo)
        names=QVBoxLayout()
        names.setSpacing(2)
        self.title=QLabel()
        self.title.setObjectName("title")
        self.subtitle=QLabel()
        names.addWidget(self.title)
        names.addWidget(self.subtitle)
        header.addLayout(names,1)
        layout.addLayout(header)
        layout.addSpacing(11)
        self.buttons=[ExternalLink(name,url) for name,url in LINKS]
        for button in self.buttons[:-1]:
            layout.addWidget(button)
        layout.addSpacing(12)
        self.credit=QLabel()
        self.credit.setObjectName("credit")
        layout.addWidget(self.credit)
        self.thanks=QLabel()
        self.thanks.setWordWrap(True)
        layout.addWidget(self.thanks)
        layout.addSpacing(3)
        layout.addWidget(self.buttons[-1])
        layout.addSpacing(4)
        license_label=QLabel("GPL-3.0-or-later")
        license_label.setObjectName("license")
        layout.addWidget(license_label)
        self.setFixedWidth(388)
        self.set_language(zh)

    def set_language(self,zh):
        self.setWindowTitle("关于 蜘蛛感应" if zh else "About Spider Sense")
        self.title.setText("蜘蛛感应" if zh else "Spider Sense")
        self.subtitle.setText(f"Le Mans Ultimate    /    {VERSION}")
        self.credit.setText("基于 TinyPedal 开发" if zh else "Built on TinyPedal")
        self.thanks.setText("感谢 Xiang (S.Victor) 和所有 TinyPedal 贡献者，\n也谢谢 GPT6.3Astra 的帮助。\n是你们让这个想法成为可能。"
                            if zh else "Thank you to Xiang (S.Victor), all the TinyPedal\ncontributors, and GPT6.3Astra\nfor making this idea possible.")
        for button,(name,_) in zip(self.buttons,LINKS):
            button.setText(name.replace("Bilibili","哔哩哔哩") if zh else name)
            button.setAccessibleDescription("在浏览器中打开" if zh else "Open in browser")
        self.layout().invalidate()
        self.setFixedHeight(self.layout().totalHeightForWidth(self.width()))
