[app]
title = TicTacToe
package.name = tictactoe
package.domain = org.example

# Your source code is here
source.dir = .

# Entry point (your main script)
entrypoint = main.py

# Version
version = 0.1

# Requirements
requirements = python3,kivy

# Orientation
orientation = landscape

# Fullscreen (0 = no, 1 = yes)
fullscreen = 1

# App icon (use App.png you already have)
icon.filename = App.png

# (str) Presplash of the application
presplash.filename = loading_img.png

# Permissions (for online play)
android.permissions = INTERNET

android.gradle_arguments = -Xmx2048m
android.archs = armeabi-v7a