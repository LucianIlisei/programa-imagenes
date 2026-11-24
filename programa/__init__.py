"""Imágenes-Lucian (antes, programa de imágenes de 21 Days In).

Lee la lista de escenas de un episodio, monta los prompts con los bloques
de su estilo (cada episodio lleva el suyo), llama a la API de Gemini y genera
una imagen por escena para que el creador la apruebe, la corrija o la regenere.
La página Imágenes (el Estudio) sirve para crear o editar imágenes sueltas con libertad.
Desde la 0.10, los canales de ejercicios se generan gratis en ComfyUI (canal_ejercicios.py), con un juez
(juez/) que elige la mejor de varias candidatas.
"""

VERSION = "0.15.13"
