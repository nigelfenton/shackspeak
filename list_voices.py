import pyttsx3
e = pyttsx3.init()
for i, v in enumerate(e.getProperty("voices")):
    langs = getattr(v, "languages", "")
    print("%2d  %-32s  %s" % (i, v.name, v.id))
