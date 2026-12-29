# Imagens 3D da pasta `barra-e-prato`

Feitas com Blender pelo Python (`pip install bpy==5.2.6`, Python 3.13). `FONTE` é o arquivo da fonte Gabarito, peso 900.

```bash
C="X=3.1 D=4.9 lente=20.4 mira=0 altura=0 fonte=$FONTE"
python cena.py barra lado-treino.png 2800 896 80 $C x0=0 x1=.22 arroz=10 salada=0 feijoes=2 frango=0 chave=230 contra=60 mundo=.45
python cena.py barra lado-dieta.png 2800 896 80 $C x0=.78 x1=1 giro=75 espelho=-1 comida=1.14 arroz=3600 morro=.20 morrof=.11 frx=.26 fry=.03 chave2=210 mundo=.42   # recorte (0,108,452,788)
python cena.py barra ferro.png 2800 896 48 $C x0=.22 x1=.78 y0=.455 y1=.545 giro=-85 arroz=500 feijoes=60 morro=.20 morrof=.11 chave=230 chave2=210 mundo=.43 contra=60
python cena.py anilha anilha.png 300 300 40 lente=122 chave=300 enche=70
python cena.py close-treino close-treino.png 1400 744 48 fonte=$FONTE f=.28 pz=.75 px=1.75 py=-2.7 az=.36 ax=-.05 lente=50 contra=130
python cena.py close-dieta close-dieta.png 1400 744 48 fundo=1 mesa=#efe6ff arroz=3600 morro=.22 morrof=.12 f=.8 fy=-.2 lente=69 pz=2.5 py=-2.0 ax=0 ay=-.10 frx=-.16 frg=-.16 fry=.04 frz=.17
python cena.py fone fone-app.png 640 1200 48 tela=b.png ang=0 cz=0 lente=147 mundo=.28 corpo=#b7abcf
```

Celulares: `telas.html` tem as três telas (`#a` mensagem, `#b` aplicativo, `#c` chamada), capturadas em 3x. Mensagem usa `ang=17` e chamada usa `ang=-17`. Precisa de `logo.png` e `arthur.webp` na mesma pasta; a foto não fica neste repositório.
