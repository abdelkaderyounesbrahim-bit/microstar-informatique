"""Seed a believable sample catalogue using real product photo URLs for local demonstrations.

Only inserts missing records; it never deletes or overwrites existing store data.
Run inside the backend container with:
    python -m backend.app.seed_demo
"""
from __future__ import annotations

import os
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy import inspect, select
from sqlalchemy.orm import Session, sessionmaker

from database.models import (
    BlogPost,
    Brand,
    Bundle,
    Campaign,
    Category,
    Offer,
    Order,
    OrderItem,
    Product,
    utcnow_naive,
)
from database.session import build_engine


# Prices are illustrative storefront values in DZD. Review them and availability
# before accepting real customer orders from a populated demonstration database.
CATEGORIES: list[dict[str, str]] = [
    {"slug": "ordinateurs-portables", "ar": "حواسيب محمولة", "fr": "Ordinateurs portables", "en": "Laptops", "visual": "laptop"},
    {"slug": "gaming", "ar": "حواسيب الألعاب", "fr": "PC Gaming", "en": "Gaming PCs", "visual": "gaming"},
    {"slug": "ordinateurs-bureau", "ar": "حواسيب مكتبية", "fr": "PC de bureau", "en": "Desktop PCs", "visual": "desktop"},
    {"slug": "ecrans", "ar": "الشاشات", "fr": "Écrans", "en": "Monitors", "visual": "monitor"},
    {"slug": "imprimantes", "ar": "الطابعات", "fr": "Imprimantes", "en": "Printers", "visual": "printer"},
    {"slug": "composants", "ar": "مكونات الحاسوب", "fr": "Composants", "en": "Components", "visual": "component"},
    {"slug": "accessoires", "ar": "الإكسسوارات", "fr": "Accessoires", "en": "Accessories", "visual": "accessory"},
    {"slug": "projecteurs", "ar": "أجهزة العرض (Data Show)", "fr": "Vidéoprojecteurs", "en": "Projectors", "visual": "projector"},
    {"slug": "cables", "ar": "الكابلات والمحولات", "fr": "Câbles & adaptateurs", "en": "Cables & adapters", "visual": "cable"},
    {"slug": "chargeurs", "ar": "الشواحن", "fr": "Chargeurs", "en": "Chargers", "visual": "charger"},
    {"slug": "processeurs", "ar": "المعالجات (CPU)", "fr": "Processeurs", "en": "Processors", "visual": "cpu"},
    {"slug": "cartes-graphiques", "ar": "بطاقات الرسوميات (GPU)", "fr": "Cartes graphiques", "en": "Graphics cards", "visual": "gpu"},
    {"slug": "ram", "ar": "ذاكرة الوصول العشوائي RAM", "fr": "Mémoire RAM", "en": "RAM memory", "visual": "ram"},
    {"slug": "ssd", "ar": "أقراص SSD", "fr": "Stockage SSD", "en": "SSD storage", "visual": "ssd"},
    {"slug": "hdd", "ar": "أقراص HDD", "fr": "Disques durs HDD", "en": "Hard drives", "visual": "hdd"},
    {"slug": "cartes-meres", "ar": "اللوحات الأم (Motherboards)", "fr": "Cartes mères", "en": "Motherboards", "visual": "motherboard"},
    {"slug": "bureaux", "ar": "المكاتب", "fr": "Bureaux", "en": "Desks", "visual": "desk"},
    {"slug": "chaises", "ar": "الكراسي", "fr": "Chaises", "en": "Chairs", "visual": "chair"},
]

BRANDS = ["ASUS", "Lenovo", "HP", "Dell", "MSI", "Acer", "Samsung", "Logitech", "Kingston", "Canon", "Epson", "TP-Link", "JBL", "MICROSTAR", "BenQ", "UGREEN", "Anker", "AMD", "Intel", "Gigabyte", "Corsair", "Seagate", "Western Digital", "hjh OFFICE", "IKEA"]

PRODUCTS: list[dict[str, Any]] = [
    {"slug":"asus-vivobook-15-i5", "sku":"MS-LT-1501", "name":"ASUS Vivobook 15 Core i5", "ar":"ASUS Vivobook 15 بمعالج Core i5", "fr":"ASUS Vivobook 15 Core i5", "en":"ASUS Vivobook 15 Core i5", "brand":"ASUS", "category":"ordinateurs-portables", "price":"139900", "old":"149900", "kind":"laptop", "featured":True, "views":186},
    {"slug":"lenovo-thinkpad-e14", "sku":"MS-LT-1402", "name":"Lenovo ThinkPad E14", "ar":"Lenovo ThinkPad E14 للأعمال", "fr":"Lenovo ThinkPad E14 professionnel", "en":"Lenovo ThinkPad E14 Business", "brand":"Lenovo", "category":"ordinateurs-portables", "price":"169900", "old":"", "kind":"laptop", "featured":True, "views":142},
    {"slug":"hp-elitebook-840-g8", "sku":"MS-LT-8408", "name":"HP EliteBook 840 G8", "ar":"HP EliteBook 840 G8", "fr":"HP EliteBook 840 G8", "en":"HP EliteBook 840 G8", "brand":"HP", "category":"ordinateurs-portables", "price":"174900", "old":"184900", "kind":"laptop", "featured":True, "views":211},
    {"slug":"acer-aspire-5-ryzen", "sku":"MS-LT-0503", "name":"Acer Aspire 5 Ryzen 5", "ar":"Acer Aspire 5 Ryzen 5", "fr":"Acer Aspire 5 Ryzen 5", "en":"Acer Aspire 5 Ryzen 5", "brand":"Acer", "category":"ordinateurs-portables", "price":"149900", "old":"", "kind":"laptop", "featured":False, "views":97},
    {"slug":"asus-tuf-gaming-a15", "sku":"MS-GM-A155", "name":"ASUS TUF Gaming A15", "ar":"ASUS TUF Gaming A15 للألعاب", "fr":"ASUS TUF Gaming A15", "en":"ASUS TUF Gaming A15", "brand":"ASUS", "category":"gaming", "price":"268000", "old":"284000", "kind":"gaming", "featured":True, "views":318},
    {"slug":"msi-katana-15", "sku":"MS-GM-K155", "name":"MSI Katana 15 Gaming", "ar":"MSI Katana 15 Gaming", "fr":"MSI Katana 15 Gaming", "en":"MSI Katana 15 Gaming", "brand":"MSI", "category":"gaming", "price":"319900", "old":"", "kind":"gaming", "featured":True, "views":263},
    {"slug":"desktop-ryzen-5-5600", "sku":"MS-PC-R560", "name":"PC Desktop Ryzen 5 5600", "ar":"حاسوب مكتبي Ryzen 5 5600", "fr":"PC Desktop Ryzen 5 5600", "en":"Ryzen 5 5600 Desktop PC", "brand":"MICROSTAR", "category":"ordinateurs-bureau", "price":"164900", "old":"", "kind":"desktop", "featured":True, "views":119},
    {"slug":"desktop-core-i5-12400", "sku":"MS-PC-I524", "name":"PC Desktop Core i5 12400", "ar":"حاسوب مكتبي Core i5 12400", "fr":"PC Desktop Core i5 12400", "en":"Core i5 12400 Desktop PC", "brand":"MICROSTAR", "category":"ordinateurs-bureau", "price":"179900", "old":"189900", "kind":"desktop", "featured":False, "views":83},
    {"slug":"samsung-essential-24-monitor", "sku":"MS-MN-2401", "name":"Samsung Essential 24 inch Monitor", "ar":"شاشة Samsung Essential بحجم 24 بوصة", "fr":"Écran Samsung Essential 24 pouces", "en":"Samsung Essential 24-inch Monitor", "brand":"Samsung", "category":"ecrans", "price":"33900", "old":"36900", "kind":"monitor", "featured":True, "views":154},
    {"slug":"hp-laserjet-m111", "sku":"MS-PR-M111", "name":"HP LaserJet M111 Printer", "ar":"طابعة HP LaserJet M111", "fr":"Imprimante HP LaserJet M111", "en":"HP LaserJet M111 Printer", "brand":"HP", "category":"imprimantes", "price":"29500", "old":"", "kind":"printer", "featured":True, "views":128},
    {"slug":"epson-ecotank-l3250", "sku":"MS-PR-L325", "name":"Epson EcoTank L3250", "ar":"طابعة Epson EcoTank L3250", "fr":"Epson EcoTank L3250", "en":"Epson EcoTank L3250", "brand":"Epson", "category":"imprimantes", "price":"58900", "old":"62900", "kind":"printer", "featured":False, "views":102},
    {"slug":"kingston-nv2-1tb", "sku":"MS-CP-NV21", "name":"Kingston NV2 NVMe SSD 1TB", "ar":"قرص Kingston NV2 SSD سعة 1TB", "fr":"SSD Kingston NV2 NVMe 1 To", "en":"Kingston NV2 NVMe SSD 1TB", "brand":"Kingston", "category":"composants", "price":"13900", "old":"", "kind":"component", "featured":True, "views":205},
    {"slug":"kingston-fury-16gb-ddr4", "sku":"MS-CP-F16D", "name":"Kingston Fury 16GB DDR4 RAM", "ar":"ذاكرة Kingston Fury 16GB DDR4", "fr":"Mémoire Kingston Fury 16 Go DDR4", "en":"Kingston Fury 16GB DDR4 Memory", "brand":"Kingston", "category":"composants", "price":"9800", "old":"10900", "kind":"component", "featured":False, "views":163},
    {"slug":"logitech-mk270-combo", "sku":"MS-AC-MK27", "name":"Logitech MK270 Wireless Combo", "ar":"لوحة مفاتيح وفأرة Logitech MK270", "fr":"Ensemble sans fil Logitech MK270", "en":"Logitech MK270 Wireless Combo", "brand":"Logitech", "category":"accessoires", "price":"6500", "old":"", "kind":"accessory", "featured":True, "views":174},
    {"slug":"logitech-g502-hero", "sku":"MS-AC-G502", "name":"Logitech G502 HERO Mouse", "ar":"فأرة ألعاب Logitech G502 HERO", "fr":"Souris gaming Logitech G502 HERO", "en":"Logitech G502 HERO Gaming Mouse", "brand":"Logitech", "category":"accessoires", "price":"12900", "old":"14500", "kind":"accessory", "featured":False, "views":231},
    {"slug":"jbl-quantum-100-headset", "sku":"MS-AC-JQ10", "name":"JBL Quantum 100 Headset", "ar":"سماعة JBL Quantum 100", "fr":"Casque JBL Quantum 100", "en":"JBL Quantum 100 Headset", "brand":"JBL", "category":"accessoires", "price":"6800", "old":"", "kind":"accessory", "featured":False, "views":91},
    {"slug":"tp-link-archer-ax23", "sku":"MS-AC-AX23", "name":"TP-Link Archer AX23 Wi-Fi 6", "ar":"راوتر TP-Link Archer AX23 Wi-Fi 6", "fr":"Routeur TP-Link Archer AX23 Wi-Fi 6", "en":"TP-Link Archer AX23 Wi-Fi 6 Router", "brand":"TP-Link", "category":"accessoires", "price":"10900", "old":"11900", "kind":"accessory", "featured":False, "views":76},
    {"slug":"laptop-backpack-15", "sku":"MS-AC-BAG15", "name":"Urban Laptop Backpack 15.6 inch", "ar":"حقيبة حاسوب محمول 15.6 بوصة", "fr":"Sacoche ordinateur 15,6 pouces", "en":"15.6-inch Laptop Backpack", "brand":"MICROSTAR", "category":"accessoires", "price":"3900", "old":"", "kind":"accessory", "featured":False, "views":64},
    {"slug":"epson-eb-e01-projector", "sku":"MS-PJ-EBE01", "name":"Epson EB-E01 XGA 3LCD Projector", "ar":"جهاز عرض Epson EB-E01 بتقنية 3LCD ودقة XGA", "fr":"Vidéoprojecteur Epson EB-E01 XGA 3LCD", "en":"Epson EB-E01 XGA 3LCD Projector", "brand":"Epson", "category":"projecteurs", "price":"109900", "old":"", "kind":"projector", "featured":True, "views":174, "short":"Projecteur 3LCD XGA 3 300 lumens avec HDMI et correction Keystone.", "description":"Vidéoprojecteur Epson EB-E01 avec technologie 3LCD, résolution XGA 1024 × 768, luminosité de 3 300 lumens et entrée HDMI. Convient aux présentations en salle de réunion, aux cours et aux installations bureautiques."},
    {"slug":"benq-ms560-projector", "sku":"MS-PJ-MS560", "name":"BenQ MS560 Business Projector", "ar":"جهاز عرض BenQ MS560 للأعمال", "fr":"Vidéoprojecteur professionnel BenQ MS560", "en":"BenQ MS560 Business Projector", "brand":"BenQ", "category":"projecteurs", "price":"139900", "old":"149900", "kind":"projector", "featured":False, "views":121, "short":"Projecteur DLP professionnel 4 000 ANSI lumens avec connectique HDMI.", "description":"Vidéoprojecteur BenQ MS560 conçu pour les réunions et les présentations professionnelles. Technologie DLP, luminosité annoncée de 4 000 ANSI lumens, contraste 20 000:1 et connectique HDMI pour une installation polyvalente."},
    {"slug":"ugreen-hdmi-21-cable-2m", "sku":"MS-CB-HDMI21", "name":"UGREEN HDMI 2.1 8K Cable 2m", "ar":"كابل UGREEN HDMI 2.1 بطول 2 متر ودعم 8K", "fr":"Câble UGREEN HDMI 2.1 8K — 2 m", "en":"UGREEN HDMI 2.1 8K Cable 2m", "brand":"UGREEN", "category":"cables", "price":"2900", "old":"", "kind":"cable", "featured":True, "views":96, "short":"Câble HDMI 2.1 tressé de 2 m, jusqu'à 8K et 48 Gbit/s.", "description":"Câble UGREEN HDMI 2.1 de 2 mètres avec gaine tressée. Adapté aux écrans, téléviseurs, vidéoprojecteurs et consoles compatibles avec les résolutions haute définition et les fonctions HDMI 2.1."},
    {"slug":"ugreen-uno-usbc-100w-cable", "sku":"MS-CB-UC100", "name":"UGREEN Uno USB-C to USB-C 100W Cable", "ar":"كابل UGREEN USB-C إلى USB-C بقدرة 100W", "fr":"Câble UGREEN Uno USB-C vers USB-C 100 W", "en":"UGREEN Uno USB-C to USB-C 100W Cable", "brand":"UGREEN", "category":"cables", "price":"2400", "old":"", "kind":"cable", "featured":False, "views":87, "short":"Câble USB-C tressé avec charge Power Delivery jusqu'à 100 W.", "description":"Câble UGREEN USB-C vers USB-C avec prise en charge de la charge Power Delivery jusqu'à 100 W et transfert de données USB 2.0. Compatible avec les appareils USB-C prenant en charge la charge PD."},
    {"slug":"tp-link-cat6-ethernet-cable-3m", "sku":"MS-CB-CAT6-03", "name":"TP-Link Cat6 Ethernet Cable 3m", "ar":"كابل شبكة TP-Link Cat6 بطول 3 أمتار", "fr":"Câble réseau TP-Link Cat6 — 3 m", "en":"TP-Link Cat6 Ethernet Cable 3m", "brand":"TP-Link", "category":"cables", "price":"1200", "old":"", "kind":"cable", "featured":False, "views":63, "short":"Câble réseau Cat6 RJ45 de 3 m pour connexion Ethernet filaire.", "description":"Câble Ethernet Cat6 de 3 mètres avec connecteurs RJ45, destiné aux connexions réseau filaires entre routeurs, switchs, ordinateurs et équipements compatibles."},
    {"slug":"anker-735-65w-gan-charger", "sku":"MS-CH-ANK735", "name":"Anker 735 GaNPrime 65W Charger", "ar":"شاحن Anker 735 GaNPrime بقدرة 65W", "fr":"Chargeur Anker 735 GaNPrime 65 W", "en":"Anker 735 GaNPrime 65W Charger", "brand":"Anker", "category":"chargeurs", "price":"11900", "old":"12900", "kind":"charger", "featured":True, "views":156, "short":"Chargeur GaN 65 W avec deux ports USB-C et un port USB-A.", "description":"Chargeur compact Anker 735 GaNPrime de 65 W avec deux sorties USB-C et une sortie USB-A. La puissance disponible varie selon le nombre de ports utilisés et les appareils connectés."},
    {"slug":"ugreen-uno-65w-charger", "sku":"MS-CH-UG65", "name":"UGREEN Uno GaN 65W USB-C Charger", "ar":"شاحن UGREEN Uno GaN USB-C بقدرة 65W", "fr":"Chargeur UGREEN Uno GaN USB-C 65 W", "en":"UGREEN Uno GaN 65W USB-C Charger", "brand":"UGREEN", "category":"chargeurs", "price":"9900", "old":"", "kind":"charger", "featured":False, "views":98, "short":"Chargeur GaN 65 W avec 2 ports USB-C, 1 port USB-A et affichage LED.", "description":"Chargeur UGREEN Uno GaN 65 W équipé de deux ports USB-C et d'un port USB-A. Prend en charge la charge rapide PD et permet d'alimenter plusieurs appareils avec répartition intelligente de la puissance."},
    {"slug":"amd-ryzen-5-5600x", "sku":"MS-CPU-R55600X", "name":"AMD Ryzen 5 5600X Processor", "ar":"معالج AMD Ryzen 5 5600X بست أنوية", "fr":"Processeur AMD Ryzen 5 5600X", "en":"AMD Ryzen 5 5600X Processor", "brand":"AMD", "category":"processeurs", "price":"32900", "old":"", "kind":"cpu", "featured":True, "views":211, "short":"Processeur AM4 6 cœurs / 12 threads, boost jusqu'à 4,6 GHz.", "description":"Processeur de bureau AMD Ryzen 5 5600X : 6 cœurs, 12 threads, fréquence de base de 3,7 GHz et boost jusqu'à 4,6 GHz. Socket AM4, TDP 65 W et solution thermique Wraith Stealth dans la version BOX."},
    {"slug":"intel-core-i5-12400", "sku":"MS-CPU-I512400", "name":"Intel Core i5-12400 Desktop Processor", "ar":"معالج Intel Core i5-12400 بست أنوية", "fr":"Processeur Intel Core i5-12400", "en":"Intel Core i5-12400 Desktop Processor", "brand":"Intel", "category":"processeurs", "price":"35900", "old":"", "kind":"cpu", "featured":False, "views":183, "short":"Processeur Intel de 12e génération, 6 cœurs et 12 threads.", "description":"Processeur Intel Core i5-12400 de 12e génération avec 6 cœurs Performance, 12 threads et fréquence turbo maximale jusqu'à 4,4 GHz. Socket LGA1700 et carte graphique Intel UHD 730 intégrée."},
    {"slug":"gigabyte-rtx-4060-windforce-oc-8gb", "sku":"MS-GPU-RTX4060", "name":"Gigabyte GeForce RTX 4060 Windforce OC 8GB", "ar":"بطاقة Gigabyte GeForce RTX 4060 Windforce OC 8GB", "fr":"Carte graphique Gigabyte GeForce RTX 4060 Windforce OC 8 Go", "en":"Gigabyte GeForce RTX 4060 Windforce OC 8GB", "brand":"Gigabyte", "category":"cartes-graphiques", "price":"119900", "old":"", "kind":"gpu", "featured":True, "views":247, "short":"Carte graphique NVIDIA GeForce RTX 4060 avec 8 Go GDDR6 et double ventilateur.", "description":"Carte graphique Gigabyte GeForce RTX 4060 Windforce OC avec 8 Go de mémoire GDDR6, interface PCI Express 4.0 et système de refroidissement à deux ventilateurs. Adaptée au jeu, à la création et aux applications accélérées par GPU."},
    {"slug":"msi-rtx-3060-ventus-2x-12gb", "sku":"MS-GPU-RTX3060", "name":"MSI GeForce RTX 3060 Ventus 2X 12GB", "ar":"بطاقة MSI GeForce RTX 3060 Ventus 2X بذاكرة 12GB", "fr":"Carte graphique MSI GeForce RTX 3060 Ventus 2X 12 Go", "en":"MSI GeForce RTX 3060 Ventus 2X 12GB", "brand":"MSI", "category":"cartes-graphiques", "price":"104900", "old":"", "kind":"gpu", "featured":False, "views":168, "short":"GPU GeForce RTX 3060 avec 12 Go GDDR6 et refroidissement double ventilateur.", "description":"Carte graphique MSI GeForce RTX 3060 Ventus 2X avec 12 Go de mémoire GDDR6, bus mémoire 192 bits et refroidissement à double ventilateur. Connectique vidéo HDMI 2.1 et DisplayPort."},
    {"slug":"corsair-vengeance-lpx-16gb-ddr4", "sku":"MS-RAM-CV16D4", "name":"Corsair Vengeance LPX 16GB DDR4 3200MHz", "ar":"ذاكرة Corsair Vengeance LPX DDR4 بسعة 16GB وتردد 3200MHz", "fr":"Mémoire Corsair Vengeance LPX 16 Go DDR4 3200 MHz", "en":"Corsair Vengeance LPX 16GB DDR4 3200MHz", "brand":"Corsair", "category":"ram", "price":"11900", "old":"", "kind":"ram", "featured":True, "views":139, "short":"Barrette mémoire DDR4 16 Go, 3 200 MHz, format DIMM desktop.", "description":"Mémoire Corsair Vengeance LPX pour ordinateur de bureau, capacité 16 Go, DDR4 et fréquence annoncée jusqu'à 3 200 MHz. Vérifier la compatibilité avec la carte mère et le profil mémoire avant installation."},
    {"slug":"kingston-fury-beast-16gb-ddr5", "sku":"MS-RAM-KF16D5", "name":"Kingston FURY Beast 16GB DDR5 6000MHz", "ar":"ذاكرة Kingston FURY Beast DDR5 بسعة 16GB وتردد 6000MHz", "fr":"Mémoire Kingston FURY Beast 16 Go DDR5 6000 MHz", "en":"Kingston FURY Beast 16GB DDR5 6000MHz", "brand":"Kingston", "category":"ram", "price":"18900", "old":"", "kind":"ram", "featured":False, "views":118, "short":"Mémoire DDR5 16 Go pour plateforme desktop compatible, jusqu'à 6 000 MT/s.", "description":"Module Kingston FURY Beast DDR5 de 16 Go, conçu pour les plateformes de bureau compatibles DDR5. La fréquence prise en charge dépend du processeur, de la carte mère et des réglages mémoire."},
    {"slug":"samsung-870-evo-1tb-ssd", "sku":"MS-SSD-870E1T", "name":"Samsung 870 EVO SATA SSD 1TB", "ar":"قرص Samsung 870 EVO SSD SATA بسعة 1TB", "fr":"SSD Samsung 870 EVO SATA 1 To", "en":"Samsung 870 EVO SATA SSD 1TB", "brand":"Samsung", "category":"ssd", "price":"21900", "old":"", "kind":"ssd", "featured":True, "views":197, "short":"SSD SATA 2,5 pouces de 1 To pour PC de bureau et portable compatible.", "description":"Disque SSD Samsung 870 EVO de 1 To au format 2,5 pouces avec interface SATA. Solution de stockage pour améliorer les temps de démarrage, de chargement des applications et de transfert sur les systèmes compatibles."},
    {"slug":"wd-black-sn850x-1tb-nvme", "sku":"MS-SSD-SN85X1", "name":"WD_BLACK SN850X NVMe SSD 1TB", "ar":"قرص WD_BLACK SN850X NVMe SSD بسعة 1TB", "fr":"SSD WD_BLACK SN850X NVMe 1 To", "en":"WD_BLACK SN850X NVMe SSD 1TB", "brand":"Western Digital", "category":"ssd", "price":"32900", "old":"", "kind":"ssd", "featured":False, "views":145, "short":"SSD M.2 NVMe PCIe Gen4 de 1 To pour PC compatible.", "description":"SSD WD_BLACK SN850X NVMe de 1 To au format M.2 2280 et interface PCIe Gen4. Convient aux configurations de jeu et de création disposant d'un emplacement M.2 NVMe compatible."},
    {"slug":"seagate-barracuda-2tb-hdd", "sku":"MS-HDD-SG2T", "name":"Seagate BarraCuda 2TB 3.5-inch HDD", "ar":"قرص Seagate BarraCuda HDD بسعة 2TB", "fr":"Disque dur Seagate BarraCuda 2 To 3,5 pouces", "en":"Seagate BarraCuda 2TB 3.5-inch HDD", "brand":"Seagate", "category":"hdd", "price":"14900", "old":"", "kind":"hdd", "featured":True, "views":132, "short":"Disque dur interne 3,5 pouces de 2 To avec interface SATA.", "description":"Disque dur interne Seagate BarraCuda 2 To, format 3,5 pouces, interface SATA 6 Gb/s, vitesse de rotation 7 200 tr/min et cache 256 Mo pour le stockage de fichiers et bibliothèques multimédias."},
    {"slug":"wd-blue-2tb-hdd", "sku":"MS-HDD-WDB2T", "name":"Western Digital WD Blue 2TB HDD", "ar":"قرص Western Digital WD Blue HDD بسعة 2TB", "fr":"Disque dur Western Digital WD Blue 2 To", "en":"Western Digital WD Blue 2TB HDD", "brand":"Western Digital", "category":"hdd", "price":"13900", "old":"", "kind":"hdd", "featured":False, "views":94, "short":"Disque dur desktop WD Blue 2 To, 3,5 pouces, SATA 6 Gb/s.", "description":"Disque dur WD Blue de 2 To pour ordinateur de bureau, format 3,5 pouces et interface SATA 6 Gb/s. Vérifier la référence exacte et la compatibilité avec le boîtier avant commande."},
    {"slug":"asus-prime-b550m-a-motherboard", "sku":"MS-MB-B550MA", "name":"ASUS Prime B550M-A Motherboard", "ar":"لوحة أم ASUS Prime B550M-A بمقبس AM4", "fr":"Carte mère ASUS Prime B550M-A", "en":"ASUS Prime B550M-A Motherboard", "brand":"ASUS", "category":"cartes-meres", "price":"23900", "old":"", "kind":"motherboard", "featured":True, "views":151, "short":"Carte mère micro-ATX AMD B550 pour processeurs Ryzen AM4 et mémoire DDR4.", "description":"Carte mère ASUS Prime B550M-A au format micro-ATX avec chipset AMD B550, socket AM4, emplacements mémoire DDR4 et prise en charge du stockage M.2 et SATA. Vérifier la compatibilité du processeur et du BIOS."},
    {"slug":"msi-pro-b760m-p-ddr4-motherboard", "sku":"MS-MB-B760MP", "name":"MSI PRO B760M-P DDR4 Motherboard", "ar":"لوحة أم MSI PRO B760M-P DDR4 بمقبس LGA1700", "fr":"Carte mère MSI PRO B760M-P DDR4", "en":"MSI PRO B760M-P DDR4 Motherboard", "brand":"MSI", "category":"cartes-meres", "price":"26900", "old":"", "kind":"motherboard", "featured":False, "views":109, "short":"Carte mère micro-ATX Intel B760 LGA1700 avec mémoire DDR4 et M.2 PCIe 4.0.", "description":"Carte mère MSI PRO B760M-P DDR4 au format micro-ATX avec chipset Intel B760, socket LGA1700, prise en charge des processeurs Intel Core compatibles et mémoire DDR4. Équipée d'emplacements M.2 PCIe 4.0 et de ports SATA."},
    {"slug":"office-desk-120cm-black", "sku":"MS-OF-DSK120", "name":"MICROSTAR Office Desk 120cm", "ar":"مكتب MICROSTAR للعمل بعرض 120 سم", "fr":"Bureau de travail MICROSTAR 120 cm", "en":"MICROSTAR Office Desk 120cm", "brand":"MICROSTAR", "category":"bureaux", "price":"18900", "old":"", "kind":"desk", "featured":True, "views":82, "short":"Bureau de travail compact de 120 cm avec plateau noir et passe-câbles.", "description":"Bureau de travail compact de 120 cm avec plateau mélaminé noir, espace pour écran et accessoires et ouvertures passe-câbles. Convient à un poste informatique à domicile ou en entreprise."},
    {"slug":"hjh-office-venus-one-mesh-chair", "sku":"MS-OF-CHVENUS", "name":"hjh OFFICE VENUS ONE Mesh Office Chair", "ar":"كرسي مكتب hjh OFFICE VENUS ONE بظهر شبكي", "fr":"Fauteuil de bureau hjh OFFICE VENUS ONE en maille", "en":"hjh OFFICE VENUS ONE Mesh Office Chair", "brand":"hjh OFFICE", "category":"chaises", "price":"27900", "old":"", "kind":"chair", "featured":True, "views":103, "short":"Fauteuil de bureau en maille avec appui-tête et accoudoirs réglables.", "description":"Fauteuil de bureau hjh OFFICE VENUS ONE avec dossier et assise en maille, appui-tête réglable, accoudoirs et base à roulettes. Pensé pour l'aménagement d'un espace de travail professionnel."},
    {"slug":"ikea-lagkapten-adils-desk-140cm", "sku":"MS-OF-DSK140", "name":"IKEA LAGKAPTEN / ADILS Desk 140x60cm", "ar":"مكتب IKEA LAGKAPTEN / ADILS بقياس 140×60 سم", "fr":"Bureau IKEA LAGKAPTEN / ADILS 140 × 60 cm", "en":"IKEA LAGKAPTEN / ADILS Desk 140x60cm", "brand":"IKEA", "category":"bureaux", "price":"22900", "old":"", "kind":"desk", "featured":False, "views":74, "short":"Bureau noir-brun de 140 × 60 cm avec pieds ADILS noirs.", "description":"Bureau IKEA LAGKAPTEN / ADILS avec plateau noir-brun de 140 × 60 cm et pieds noirs. Sa surface accueille un écran, un ordinateur et les accessoires d'un poste de travail à domicile ou professionnel."},
    {"slug":"ikea-markus-office-chair", "sku":"MS-OF-CHMARKUS", "name":"IKEA MARKUS Vissle Dark Grey Office Chair", "ar":"كرسي مكتب IKEA MARKUS باللون الرمادي الداكن", "fr":"Fauteuil de bureau IKEA MARKUS gris foncé", "en":"IKEA MARKUS Vissle Dark Grey Office Chair", "brand":"IKEA", "category":"chaises", "price":"36900", "old":"", "kind":"chair", "featured":False, "views":89, "short":"Fauteuil ergonomique avec dossier haut en maille et support lombaire.", "description":"Fauteuil de bureau IKEA MARKUS en tissu Vissle gris foncé avec dossier haut en maille, appui-tête, support lombaire et roulettes. Convient à un espace de travail ou à un bureau à domicile."},
]

ARTICLES: list[dict[str, str]] = [
    {"slug":"choisir-ordinateur-portable-etudes", "title":"Comment choisir un ordinateur portable pour les études ?", "excerpt":"Les critères essentiels pour choisir un ordinateur portable fiable pour les cours, la recherche et les travaux quotidiens.", "content":"<h2>Définir votre usage</h2><p>Pour les études, privilégiez un ordinateur équilibré, facile à transporter et doté d'une bonne autonomie. La bureautique, les cours en ligne et la recherche ne demandent pas la même puissance que la création graphique ou l'ingénierie.</p><h2>Mémoire et stockage</h2><p>16 Go de RAM offrent une expérience confortable pour plusieurs années. Un SSD de 512 Go constitue un bon point de départ pour le système, les logiciels et les documents.</p><h2>Écran et confort</h2><p>Un écran Full HD mat de 14 ou 15,6 pouces convient à la majorité des étudiants. Vérifiez aussi le clavier, le poids, les ports et la qualité de la webcam.</p><h2>Demandez conseil</h2><p>Comparez les configurations réelles et choisissez selon votre budget et les logiciels utilisés dans votre formation.</p>"},
    {"slug":"ssd-vs-hdd-guide", "title":"SSD ou HDD : quelle différence et lequel choisir ?", "excerpt":"Comprendre les différences entre SSD et disque dur pour améliorer la rapidité et le stockage de votre PC.", "content":"<h2>Le SSD</h2><p>Le SSD utilise une mémoire flash. Il accélère le démarrage de Windows, l'ouverture des applications et le chargement des fichiers. Les modèles NVMe offrent des débits élevés.</p><h2>Le HDD</h2><p>Le disque dur mécanique reste intéressant pour stocker de grandes quantités de fichiers à moindre coût, mais il est plus lent et sensible aux chocs.</p><h2>Notre conseil</h2><p>Pour un ordinateur principal, installez le système sur un SSD. Un disque secondaire peut compléter le stockage lorsque vous conservez beaucoup de vidéos ou d'archives.</p>"},
    {"slug":"ordinateur-gaming-bien-choisir", "title":"Quel ordinateur choisir pour jouer aux jeux vidéo ?", "excerpt":"Processeur, carte graphique, mémoire et écran : les points à comparer avant d'acheter un PC Gaming.", "content":"<h2>La carte graphique avant tout</h2><p>La carte graphique influence fortement les performances en jeu. Choisissez-la selon la résolution de votre écran et les titres auxquels vous jouez.</p><h2>Processeur et RAM</h2><p>Un processeur récent à plusieurs cœurs et 16 Go de RAM constituent une base solide. Pour les usages lourds et le multitâche, 32 Go peuvent être utiles.</p><h2>Refroidissement</h2><p>Un bon refroidissement maintient les performances et réduit le bruit. Vérifiez les possibilités d'évolution, l'alimentation et la ventilation du boîtier.</p>"},
    {"slug":"quelle-quantite-ram-choisir", "title":"Combien de RAM faut-il pour votre ordinateur ?", "excerpt":"8, 16 ou 32 Go : choisissez la capacité mémoire adaptée à votre usage quotidien ou professionnel.", "content":"<h2>8 Go</h2><p>Cette capacité convient aux tâches simples et à une utilisation légère, avec peu d'applications ouvertes simultanément.</p><h2>16 Go</h2><p>16 Go représentent un bon équilibre pour la bureautique avancée, les études, la navigation et de nombreux jeux.</p><h2>32 Go et plus</h2><p>Les logiciels de création, les machines virtuelles et les projets exigeants peuvent bénéficier de 32 Go ou davantage. Vérifiez le type DDR et la capacité maximale supportée par la carte mère.</p>"},
    {"slug":"pc-bureau-travail-professionnel", "title":"Quelle configuration PC pour le travail de bureau ?", "excerpt":"Une configuration fiable et réactive pour la bureautique, la comptabilité, la gestion et le travail quotidien.", "content":"<h2>Une configuration équilibrée</h2><p>Un processeur moderne, 16 Go de RAM et un SSD assurent une utilisation fluide pour les logiciels de bureau et les outils de gestion.</p><h2>Écran et périphériques</h2><p>Un écran 24 pouces Full HD, un clavier confortable et une souris fiable améliorent le confort sur une longue journée.</p><h2>Évolutivité</h2><p>Prévoyez suffisamment de ports USB, une connectivité réseau stable et une possibilité d'ajouter de la mémoire ou du stockage.</p>"},
]



# Real product photographs from manufacturer and established retailer image CDNs.
# The photos are remote URLs (not AI artwork); sample prices/specifications remain illustrative.
REAL_PRODUCT_PHOTOS: dict[str, str] = {
    "asus-vivobook-15-i5": "https://in.store.asus.com/media/catalog/product/x/1/x1502za_quiet_blue_nonfngrprnt_bcklt_black_kbd_1_.jpg",
    "lenovo-thinkpad-e14": "https://quickinformatica.net/cdn/shop/files/t_2048x2048.jpg?v=1706786421",
    "hp-elitebook-840-g8": "https://d22k5h68hofcrd.cloudfront.net/catalog/product/cache/b3b166914d87ce343d4dc5ec5117b502/c/o/corvette_14l_naturalsilver_wlan_als-sku_nt_ircam_fpr_nonodd_win11_coreset_front_1.png",
    "acer-aspire-5-ryzen": "https://www.buyitdirect.ie/Images/A2NX.HWCEK.002_3_Supersize.jpg?v=3",
    "asus-tuf-gaming-a15": "https://files.pccasegear.com/images/1645057792-FA506IC-HN015W-thb.jpg",
    "msi-katana-15": "https://cdn.mos.cms.futurecdn.net/4bNYHQzzFXQsf4oj7ydxeN.jpg",
    # These two desktop demo configurations use a genuine photographed tower as an illustrative product photo.
    "desktop-ryzen-5-5600": "https://sigmatiendas.com/cdn/shop/files/6_f8bdf84a-4ebd-40c7-8f08-69e2a446dd10.jpg?v=1773088401&width=600",
    "desktop-core-i5-12400": "https://sigmatiendas.com/cdn/shop/files/6_f8bdf84a-4ebd-40c7-8f08-69e2a446dd10.jpg?v=1773088401&width=600",
    "samsung-essential-24-monitor": "https://i5-mx.walmartimages.com/gr/images/product-images/img_large/00880609478499L.jpg",
    "hp-laserjet-m111": "https://ar-media.hptiendaenlinea.com/catalog/product/cache/b3b166914d87ce343d4dc5ec5117b502/7/M/7MD68A-1_T1709569846.png",
    "epson-ecotank-l3250": "https://tehnostore.shop/upload/iblock/ef7/xvmysqgpmvjxea8bhb1usgqsx5iovhkf.png",
    "kingston-nv2-1tb": "https://img.ep-cdn.com/i/500/500/xw/xwrjgqmetzubodcfphik/kingston-1tb-m-2-nvme-snv2s-1000g-ssd-nv2-series-ssd-hard-disk-cene.jpg",
    "kingston-fury-16gb-ddr4": "https://media.kingston.com/kingston/product/FURY_Beast_Black_DDR4_2-zm-lg.jpg",
    "logitech-mk270-combo": "https://assets.logitech.com/assets/55089/mk270-gallery.png",
    "logitech-g502-hero": "https://resource.logitech.com/b_white/content/dam/gaming/en/non-braid/hyjal-g502-hero/g502-hero-gallery-2-nb.png",
    "jbl-quantum-100-headset": "https://ecommerce.datablitz.com.ph/cdn/shop/files/0050036369640_800x.jpg?v=1737435154",
    "tp-link-archer-ax23": "https://texnostar.uz/upload/iblock/a90/h3otxlkn5qcial75g34tzntfe4juzxxb.jpg",
    "laptop-backpack-15": "https://static.jazp.com/uploads_700x600/4e232bbd3c69b1708238058d3e7abb01.jpg",
    "epson-eb-e01-projector": "https://www.ooberpad.com/cdn/shop/files/Epson_EB-E01.webp?v=1744803880",
    "benq-ms560-projector": "https://media.zid.store/eaeeaeee-3342-4288-94a1-7276aeaff27d/58bd656d-b1b0-4edf-8efd-08f453c99735.webp",
    "ugreen-hdmi-21-cable-2m": "https://ecommerce.datablitz.com.ph/cdn/shop/products/6957303884018_1024x.jpg?v=1676881629",
    "ugreen-uno-usbc-100w-cable": "https://www.ugreen.com/cdn/shop/files/719ne8cdAaL_9a462951-7bdd-46f3-b9d5-6362fcae9d8a.jpg?v=1766052046&width=1445",
    "tp-link-cat6-ethernet-cable-3m": "https://www.instok.co.ke/image/cache/catalog/13.1-600x600.jpg",
    "anker-735-65w-gan-charger": "https://cdn.shopify.com/s/files/1/0493/9834/9974/files/A2667113_TD01_V1_1.png?v=1753949913&width=3840",
    "ugreen-uno-65w-charger": "https://www.ugreen.com/cdn/shop/files/a4c03bc3cfcc65f9be173e1019938cc2.webp?v=1766052018&width=1445",
    "amd-ryzen-5-5600x": "https://media.rueducommerce.fr/rd/products/74a/74aa97c92f6d11133b56bb37b040b277d88d0ef2.jpeg",
    "intel-core-i5-12400": "https://artline.ua/storage/images/products/6953/gallery/89422/1400_products_1668068286376556_0.webp",
    "gigabyte-rtx-4060-windforce-oc-8gb": "https://assets.nvidia.partners/images/png/861311bd60bf6ede94bfe7ab01e705a3.png",
    "msi-rtx-3060-ventus-2x-12gb": "https://statics.solutecpc.com.ar/GPU-0010_1.jpg",
    "corsair-vengeance-lpx-16gb-ddr4": "https://www.ryans.com/storage/products/main/corsair-vengeance-lpx-16gb-ddr4-3200mhz-black-31723005489.webp",
    "kingston-fury-beast-16gb-ddr5": "https://dynaquestpc.com/cdn/shop/files/233_c12d6efa-f001-4471-a915-74cb67d0424a.png?crop=center&height=1200&v=1755051791&width=1200",
    "samsung-870-evo-1tb-ssd": "https://c.cdnmp.net/886237972/p/l/0/ssd-1tb-samsung-870-evo-mz-77e1t0bw-2-5-7mm-sata-3-560-530-mb-s~4060.jpg",
    "wd-black-sn850x-1tb-nvme": "https://pisces.bbystatic.com/image2/BestBuy_US/images/products/9f28032b-a368-48d1-a8fe-8ab6ccb70096.jpg",
    "seagate-barracuda-2tb-hdd": "https://phucanhcdn.com/media/product/33744______c____ng_seagate_barracuda_2tb_7200rpm_sata3_256mb_5.jpg",
    "wd-blue-2tb-hdd": "https://www.jib.co.th/img_master/product/original/20221221095105_46825_352_1.jpg",
    "asus-prime-b550m-a-motherboard": "https://www.proshop.fi/Images/915x900/2858694_a964290ff7b8.png",
    "msi-pro-b760m-p-ddr4-motherboard": "https://storage-asset.msi.com/global/picture/image/feature/mb/B760M/PRO-B760M-P-DDR4/images/msi-pro_b760m-p_ddr4-3d2.png",
    "office-desk-120cm-black": "https://www.vente-directe-pme.com/3749-tm_thickbox_default/bureau-moderne-bois-120-cm.jpg",
    "hjh-office-venus-one-mesh-chair": "https://media.adeo.com/mkp/acb6e6f295045787b6cfabcaa8491f94/media.jpg",
    "ikea-lagkapten-adils-desk-140cm": "https://www.ikea.com/no/en/images/products/lagkapten-adils-desk-black-brown-black__0976118_pe813034_s5.jpg",
    "ikea-markus-office-chair": "https://www.ikea.com/nl/nl/images/products/markus-bureaustoel-vissle-donkergrijs__0724714_pe734597_s5.jpg?f=g",
}

# Previous hot-linked files that were found to be unreliable or incorrect.
# When these exact URLs are still in a seeded record, refresh them on the next data-loader run.
LEGACY_REPLACED_PHOTOS: dict[str, str] = {
    "epson-ecotank-l3250": "https://cdn.pdx.stibosystems.com/submitted/assets/73fc40d2-58cf-334d-a8ab-be4ebec69b2e/f6076b0a-79fb-594f-9bb5-d57e27c80ee9/f6076b0a-79fb-594f-9bb5-d57e27c80ee9_m_jpg_1.jpg?v=1762979357330",
    "kingston-nv2-1tb": "https://proline.pl/pic_exp/snv2s-1000g_1.jpg",
    "benq-ms560-projector": "https://www.getic.lv/images/catalogue/4884/1-66ac84ce54489-medium.jpg",
    "tp-link-cat6-ethernet-cable-3m": "https://www.instok.co.ke/image/cache/catalog/13.1-1000x1000.jpg",
}

SSD_HDD_ARTICLE_PHOTO = "https://storage.toutoulliou.com/bestdiskprices/ssd-vs-hdd-which-storage-drive-is-right-for-you/ssd-vs-hdd-which-storage-drive-is-right-for-you.webp"
YEAR_END_CAMPAIGN_PHOTO = "https://futurefive.com.au/uploads/story/2025/12/05/compatible_xmas.jpg"
COMPONENTS_CATEGORY_PHOTO = "https://njcomputerstt.com/cdn/shop/collections/360x360-pc-parts.png?v=1776197376"

ARTICLE_COVER_PHOTOS: dict[str, str] = {
    "choisir-ordinateur-portable-etudes": REAL_PRODUCT_PHOTOS["asus-vivobook-15-i5"],
    "ssd-vs-hdd-guide": SSD_HDD_ARTICLE_PHOTO,
    "ordinateur-gaming-bien-choisir": REAL_PRODUCT_PHOTOS["asus-tuf-gaming-a15"],
    "quelle-quantite-ram-choisir": REAL_PRODUCT_PHOTOS["kingston-fury-16gb-ddr4"],
    "pc-bureau-travail-professionnel": REAL_PRODUCT_PHOTOS["desktop-ryzen-5-5600"],
}

CATEGORY_PHOTOS = {
    "ordinateurs-portables": REAL_PRODUCT_PHOTOS["asus-vivobook-15-i5"],
    "gaming": REAL_PRODUCT_PHOTOS["asus-tuf-gaming-a15"],
    "ordinateurs-bureau": REAL_PRODUCT_PHOTOS["desktop-ryzen-5-5600"],
    "ecrans": REAL_PRODUCT_PHOTOS["samsung-essential-24-monitor"],
    "imprimantes": REAL_PRODUCT_PHOTOS["epson-ecotank-l3250"],
    "composants": COMPONENTS_CATEGORY_PHOTO,
    "accessoires": REAL_PRODUCT_PHOTOS["logitech-mk270-combo"],
    "projecteurs": REAL_PRODUCT_PHOTOS["epson-eb-e01-projector"],
    "cables": REAL_PRODUCT_PHOTOS["ugreen-hdmi-21-cable-2m"],
    "chargeurs": REAL_PRODUCT_PHOTOS["anker-735-65w-gan-charger"],
    "processeurs": REAL_PRODUCT_PHOTOS["amd-ryzen-5-5600x"],
    "cartes-graphiques": REAL_PRODUCT_PHOTOS["gigabyte-rtx-4060-windforce-oc-8gb"],
    "ram": REAL_PRODUCT_PHOTOS["corsair-vengeance-lpx-16gb-ddr4"],
    "ssd": REAL_PRODUCT_PHOTOS["wd-black-sn850x-1tb-nvme"],
    "hdd": REAL_PRODUCT_PHOTOS["seagate-barracuda-2tb-hdd"],
    "cartes-meres": REAL_PRODUCT_PHOTOS["asus-prime-b550m-a-motherboard"],
    "bureaux": REAL_PRODUCT_PHOTOS["office-desk-120cm-black"],
    "chaises": REAL_PRODUCT_PHOTOS["hjh-office-venus-one-mesh-chair"],
}

CAMPAIGN_PHOTOS = [
    REAL_PRODUCT_PHOTOS["asus-vivobook-15-i5"],
    REAL_PRODUCT_PHOTOS["asus-tuf-gaming-a15"],
    YEAR_END_CAMPAIGN_PHOTO,
]

def seed_demo_data(db: Session, media_dir: Path) -> dict[str, int]:
    """Insert a realistic local catalogue and sample admin activity, idempotently."""
    now = utcnow_naive()
    counts = {"categories": 0, "brands": 0, "products": 0, "offers": 0, "campaigns": 0, "bundles": 0, "articles": 0, "orders": 0}
    categories: dict[str, Category] = {}
    products: dict[str, Product] = {}

    try:
        for index, item in enumerate(CATEGORIES):
            category = db.scalar(select(Category).where(Category.slug == item["slug"]))
            if category is None:
                category = Category(
                    slug=item["slug"], name=item["fr"], name_ar=item["ar"], name_latin=item["en"],
                    name_fr=item["fr"], name_en=item["en"],
                    description=f"Collection {item['fr']} chez MICROSTAR INFORMATIQUE à Tiaret.",
                    image_path=CATEGORY_PHOTOS[item["slug"]], is_active=True, sort_order=index + 1,
                )
                db.add(category)
                db.flush()
                counts["categories"] += 1
            else:
                if not category.name_latin:
                    category.name_latin = item["en"]
                # Migrate only artwork produced by the previous demo seeder; preserve store-uploaded images.
                old_art = f"/media/categories/{item['slug']}.webp"
                if (not category.image_path or category.image_path == old_art
                    or category.image_path in LEGACY_REPLACED_PHOTOS.values()):
                    category.image_path = CATEGORY_PHOTOS[item["slug"]]
            categories[item["slug"]] = category

        for brand_name in BRANDS:
            brand = db.scalar(select(Brand).where(Brand.name == brand_name))
            if brand is None:
                db.add(Brand(name=brand_name, is_active=True))
                counts["brands"] += 1

        db.flush()
        for index, item in enumerate(PRODUCTS):
            product = db.scalar(select(Product).where(Product.slug == item["slug"]))
            if product is None:
                product = db.scalar(select(Product).where(Product.sku == item["sku"]))
            if product is None:
                product = Product(
                    name=item["name"], name_ar=item["ar"], name_latin=item["name"], name_fr=item["fr"], name_en=item["en"],
                    slug=item["slug"], sku=item["sku"], brand=item["brand"],
                    short_description=item.get("short") or f"{item['name']} — sélection MICROSTAR INFORMATIQUE.",
                    description=item.get("description") or (
                        f"{item['name']}. Configuration sélectionnée pour la bureautique, les études et les usages quotidiens. "
                        "Contactez MICROSTAR INFORMATIQUE à Tiaret pour confirmer la configuration exacte, la disponibilité et la garantie."
                    ),
                    price=Decimal(item["price"]),
                    compare_at_price=Decimal(item["old"]) if item["old"] else None,
                    image_path=REAL_PRODUCT_PHOTOS[item["slug"]],
                    category=categories[item["category"]], is_featured=item["featured"], is_active=True,
                    view_count=item["views"], seo_title=item["name"],
                    seo_description=f"Découvrez {item['name']} chez MICROSTAR INFORMATIQUE à Tiaret.",
                    created_at=now - timedelta(days=(index % 24) + 1),
                    updated_at=now - timedelta(days=1),
                )
                db.add(product)
                db.flush()
                counts["products"] += 1
            else:
                if not product.name_latin:
                    product.name_latin = item["name"]
                old_demo_image = f"/media/products/{item['slug']}.webp"
                if (not product.image_path or product.image_path == old_demo_image
                    or product.image_path == LEGACY_REPLACED_PHOTOS.get(item["slug"])):
                    product.image_path = REAL_PRODUCT_PHOTOS[item["slug"]]
            products[item["slug"]] = product

        db.flush()
        offer_specs = [
            {"title":"Gaming Week — jusqu'à 12%", "description":"Sélection Gaming : profitez d'une remise sur une sélection de PC et accessoires gaming.", "type":"percent", "value":"12", "category":"gaming", "slugs":["asus-tuf-gaming-a15","msi-katana-15"], "flash":True, "end":now + timedelta(days=3)},
            {"title":"Offre Ordinateurs Portables", "description":"Une sélection de PC portables à prix avantageux pour le travail et les études.", "type":"percent", "value":"7", "category":"ordinateurs-portables", "slugs":["asus-vivobook-15-i5","hp-elitebook-840-g8"], "flash":False, "end":now + timedelta(days=18)},
            {"title":"Accessoires & Périphériques", "description":"Équipez votre espace de travail avec une sélection d'accessoires.", "type":"fixed", "value":"500", "category":"accessoires", "slugs":["logitech-mk270-combo","logitech-g502-hero","jbl-quantum-100-headset"], "flash":False, "end":now + timedelta(days=12)},
            {"title":"Flash Deal — Imprimantes", "description":"Offre à durée limitée sur une sélection d'imprimantes.", "type":"percent", "value":"5", "category":"imprimantes", "slugs":["hp-laserjet-m111","epson-ecotank-l3250"], "flash":True, "end":now + timedelta(hours=30)},
            {"title":"Upgrade PC — Composants", "description":"Sélection de processeurs, mémoire et stockage pour faire évoluer votre ordinateur.", "type":"percent", "value":"4", "category":"processeurs", "slugs":["amd-ryzen-5-5600x","intel-core-i5-12400","corsair-vengeance-lpx-16gb-ddr4","samsung-870-evo-1tb-ssd"], "flash":False, "end":now + timedelta(days=14)},
            {"title":"Projection & Présentation", "description":"Équipez votre salle de réunion ou votre salle de cours avec un vidéoprojecteur et ses accessoires.", "type":"fixed", "value":"1500", "category":"projecteurs", "slugs":["epson-eb-e01-projector","benq-ms560-projector","ugreen-hdmi-21-cable-2m"], "flash":False, "end":now + timedelta(days=16)},
            {"title":"Espace de travail", "description":"Des équipements pour aménager un poste de travail confortable.", "type":"percent", "value":"3", "category":"bureaux", "slugs":["office-desk-120cm-black","hjh-office-venus-one-mesh-chair","ikea-lagkapten-adils-desk-140cm","ikea-markus-office-chair"], "flash":False, "end":now + timedelta(days=20)},
        ]
        for spec in offer_specs:
            offer = db.scalar(select(Offer).where(Offer.title == spec["title"]))
            if offer is None:
                offer = Offer(
                    title=spec["title"], description=spec["description"], discount_type=spec["type"],
                    discount_value=Decimal(spec["value"]), category=categories[spec["category"]],
                    is_flash_deal=spec["flash"], starts_at=now - timedelta(hours=1), ends_at=spec["end"],
                    is_active=True, products=[products[s] for s in spec["slugs"]],
                )
                db.add(offer)
                counts["offers"] += 1

        campaign_specs = [
            ("مجموعة العمل والدراسة", "تجهيزات موثوقة للدراسة والأعمال المكتبية والعمل عن بُعد.", "custom"),
            ("عالم الألعاب", "تشكيلة مختارة من حواسيب الألعاب والملحقات ومكونات الحاسوب لأداء وتجربة أفضل.", "custom"),
            ("عروض نهاية السنة", "استفد من عروض مختارة على أجهزة الإعلام الآلي والملحقات بمناسبة نهاية السنة.", "year_end"),
        ]
        for index, (title, description, ctype) in enumerate(campaign_specs):
            campaign = db.scalar(select(Campaign).where(Campaign.title == title))
            if campaign is None:
                db.add(Campaign(
                    title=title, description=description, banner_path=CAMPAIGN_PHOTOS[index],
                    campaign_type=ctype, starts_at=now - timedelta(days=1), ends_at=now + timedelta(days=21), is_active=True,
                    products=[products[slug] for slug in (["asus-vivobook-15-i5", "logitech-mk270-combo"] if index == 0 else (["asus-tuf-gaming-a15", "msi-katana-15", "logitech-g502-hero"] if index == 1 else ["hp-laserjet-m111", "epson-ecotank-l3250"]))],
                ))
                counts["campaigns"] += 1
            elif ((campaign.banner_path or "").startswith("/media/campaigns/microstar-campaign-")
                  or not campaign.banner_path
                  or (title == "عروض نهاية السنة" and campaign.banner_path == LEGACY_REPLACED_PHOTOS["epson-ecotank-l3250"])):
                campaign.banner_path = CAMPAIGN_PHOTOS[index]

        bundle_specs = [
            ("باقة الطالب", "حاسوب محمول مع لوحة مفاتيح وفأرة لتجهيز مساحة دراسة عملية ومتكاملة.", "146000", ["asus-vivobook-15-i5", "logitech-mk270-combo"]),
            ("باقة المكتب الأساسية", "حاسوب مكتبي مع شاشة لتجهيز مساحة عمل مريحة وفعالة.", "190000", ["desktop-ryzen-5-5600", "samsung-essential-24-monitor"]),
            ("باقة الطباعة", "طابعة مع ملحقات أساسية لتلبية احتياجات الطباعة اليومية.", "34500", ["hp-laserjet-m111", "logitech-mk270-combo"]),
            ("باقة ترقية Ryzen", "معالج Ryzen ولوحة أم B550 وذاكرة DDR4 لترقية متوازنة للحاسوب المكتبي.", "67900", ["amd-ryzen-5-5600x", "asus-prime-b550m-a-motherboard", "corsair-vengeance-lpx-16gb-ddr4"]),
            ("باقة العروض التقديمية", "جهاز عرض Epson مع كابل HDMI للاجتماعات والتكوين والعروض التقديمية.", "111900", ["epson-eb-e01-projector", "ugreen-hdmi-21-cable-2m"]),
            ("باقة المكتب المريح", "مكتب بعرض 120 سم وكرسي مريح بظهر شبكي لتجهيز مساحة العمل.", "44900", ["office-desk-120cm-black", "hjh-office-venus-one-mesh-chair"]),
            ("باقة مكتب IKEA", "مكتب IKEA LAGKAPTEN / ADILS مع كرسي IKEA MARKUS المريح.", "57900", ["ikea-lagkapten-adils-desk-140cm", "ikea-markus-office-chair"]),
        ]
        for title, description, price, slugs in bundle_specs:
            bundle = db.scalar(select(Bundle).where(Bundle.title == title))
            if bundle is None:
                db.add(Bundle(title=title, description=description, bundle_price=Decimal(price), image_path=REAL_PRODUCT_PHOTOS[slugs[0]], is_active=True, products=[products[s] for s in slugs]))
                counts["bundles"] += 1
            elif not bundle.image_path:
                bundle.image_path = REAL_PRODUCT_PHOTOS[slugs[0]]

        for index, article in enumerate(ARTICLES):
            if db.scalar(select(BlogPost.id).where(BlogPost.slug == article["slug"])) is None:
                db.add(BlogPost(
                    title=article["title"], slug=article["slug"], excerpt=article["excerpt"], content=article["content"],
                    cover_image=ARTICLE_COVER_PHOTOS[article["slug"]],
                    meta_title=article["title"][:180], meta_description=article["excerpt"][:320],
                    is_published=True, published_at=now - timedelta(days=index + 1),
                    created_at=now - timedelta(days=index + 2), updated_at=now - timedelta(days=1),
                ))
                counts["articles"] += 1
            else:
                old_cover_prefix = "/media/campaigns/microstar-campaign-"
                if (article_post := db.scalar(select(BlogPost).where(BlogPost.slug == article["slug"]))) and (
                    (article_post.cover_image or "").startswith(old_cover_prefix)
                    or (article["slug"] == "ssd-vs-hdd-guide" and article_post.cover_image == LEGACY_REPLACED_PHOTOS["kingston-nv2-1tb"])
                ):
                    article_post.cover_image = ARTICLE_COVER_PHOTOS[article["slug"]]

        db.flush()
        order_specs = [
            ("MS-2026-81001", "Karim", "Benziane", "0550000001", "Tiaret", "Tiaret", "new", [("asus-vivobook-15-i5", 1)]),
            ("MS-2026-81002", "Amel", "Kaci", "0550000002", "Tiaret", "Sougueur", "confirmed", [("hp-elitebook-840-g8", 1), ("logitech-mk270-combo", 1)]),
            ("MS-2026-81003", "Yacine", "Mansouri", "0550000003", "Oran", "Oran", "confirmed", [("kingston-nv2-1tb", 2)]),
            ("MS-2026-81004", "Nadia", "Benali", "0550000004", "Tlemcen", "Tlemcen", "new", [("epson-ecotank-l3250", 1)]),
            ("MS-2026-81005", "Sofiane", "Boukhalfa", "0550000005", "Sidi Bel Abbès", "Sidi Bel Abbès", "cancelled", [("logitech-g502-hero", 1)]),
            ("MS-2026-81006", "Lina", "Hadji", "0550000006", "Alger", "Bab Ezzouar", "confirmed", [("asus-tuf-gaming-a15", 1)]),
            ("MS-2026-81007", "Amine", "Rahmani", "0550000007", "Tiaret", "Frenda", "new", [("samsung-essential-24-monitor", 1), ("jbl-quantum-100-headset", 1)]),
            ("MS-2026-81008", "Sara", "Mokhtar", "0550000008", "Mascara", "Mascara", "new", [("hp-laserjet-m111", 1)]),
            ("MS-2026-81009", "Nabil", "Brahimi", "0550000009", "Tiaret", "Tiaret", "confirmed", [("epson-eb-e01-projector", 1), ("ugreen-hdmi-21-cable-2m", 1)]),
            ("MS-2026-81010", "Rania", "Meziane", "0550000010", "Alger", "Kouba", "new", [("gigabyte-rtx-4060-windforce-oc-8gb", 1)]),
            ("MS-2026-81011", "Walid", "Saidi", "0550000011", "Oran", "Bir El Djir", "confirmed", [("wd-black-sn850x-1tb-nvme", 1), ("corsair-vengeance-lpx-16gb-ddr4", 1)]),
            ("MS-2026-81012", "Meriem", "Cherif", "0550000012", "Tlemcen", "Tlemcen", "new", [("office-desk-120cm-black", 1), ("hjh-office-venus-one-mesh-chair", 1)]),
        ]
        for index, (reference, first, last, phone, wilaya, municipality, status, lines) in enumerate(order_specs):
            if db.scalar(select(Order.id).where(Order.reference == reference)) is not None:
                continue
            order_items: list[OrderItem] = []
            total = Decimal("0")
            for slug, quantity in lines:
                product = products[slug]
                unit = Decimal(product.price)
                line_total = unit * quantity
                total += line_total
                order_items.append(OrderItem(
                    product=product, product_name=product.name, sku=product.sku or "", quantity=quantity,
                    unit_price=unit, line_total=line_total,
                ))
            order = Order(
                reference=reference, first_name=first, last_name=last, phone=phone, wilaya=wilaya,
                municipality=municipality, address="Adresse de démonstration", customer_note="",
                internal_note="بيانات عرض تجريبية — لا تتصل بهذا الرقم ولا تعتمد الطلب كطلب حقيقي.",
                subtotal=total, total=total, status=status, items=order_items,
                created_at=now - timedelta(days=(index * 3 + 1), hours=index % 4),
            )
            db.add(order)
            counts["orders"] += 1

        db.commit()
    except Exception:
        db.rollback()
        raise
    return counts


def main() -> int:
    from backend.app.core.config import settings

    runtime_env = os.getenv("APP_ENV", "development").strip().casefold()
    if runtime_env in {"production", "prod", "live"} and os.getenv("MICROSTAR_ALLOW_DEMO_SEED") != "YES":
        print("[BLOCKED] Demo data is disabled in production environments.")
        print("This script only adds illustrative local data. Do not seed the live store.")
        return 2

    engine = build_engine(settings.database_url)
    tables = set(inspect(engine).get_table_names())
    required = {"categories", "brands", "products", "offers", "campaigns", "bundles", "orders", "order_items", "blog_posts"}
    missing = sorted(required - tables)
    if missing:
        print("[ERROR] Database schema is not ready. Start MICROSTAR first to run Alembic migrations.")
        print("Missing tables: " + ", ".join(missing))
        engine.dispose()
        return 3

    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    db = factory()
    try:
        print("Adding a realistic sample catalogue without changing existing records...")
        counts = seed_demo_data(db, settings.media_dir)
        try:
            from backend.app.core.cache import cache_invalidate_catalog
            cache_invalidate_catalog()
        except Exception:
            pass
        print("\n[OK] Store data is ready:")
        for key, value in counts.items():
            print(f"  {key:12s}: {value} added")
        print("\nExisting records were kept. Running this command again will not duplicate seeded records.")
        print("NOTE: Product prices are illustrative. Sample order phone numbers must not be contacted.")
        return 0
    except Exception as exc:
        print(f"[ERROR] Could not seed data: {exc}")
        return 1
    finally:
        db.close()
        engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
