import unittest

from PIL import Image, ImageDraw
from streamlit.testing.v1 import AppTest

from fabric import render, sample, silhouette


class FabricTests(unittest.TestCase):
    def studio(self):
        app = AppTest.from_file("app.py", default_timeout=30)
        app.session_state["account"] = "tester"
        app.session_state["drawing_session"] = "test"
        return app.run()

    def test_account(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from unittest.mock import patch
        import accounts
        with TemporaryDirectory() as tmp, patch.object(accounts, "DB", Path(tmp)/"test.db"):
            app = AppTest.from_file("app.py", default_timeout=30).run()
            self.assertFalse(app.file_uploader)
            app.radio[0].set_value("Create account").run()
            def submit(*fields):
                for box, value in zip(app.text_input, fields):
                    box.set_value(value)
                app.button[0].click().run()
                self.assertFalse(app.exception)
            pwd = "demo test phrase"
            submit("tester",pwd,"mismatch")
            self.assertTrue(app.error)
            submit("tester",pwd,pwd)
            self.assertTrue(app.file_uploader)
            old = app.session_state["drawing_session"]
            app.button(key="logout").click().run()
            self.assertFalse(app.file_uploader)
            app.radio[0].set_value("Sign in").run()
            submit("tester","wrong")
            self.assertTrue(app.error)
            self.assertFalse(app.file_uploader)
            submit("tester",pwd)
            self.assertTrue(app.file_uploader)
            self.assertNotEqual(old,app.session_state["drawing_session"])
            self.assertNotIn(pwd.encode(), accounts.DB.read_bytes())

    def test_blends(self):
        from fabric import BLENDS
        image = Image.new("RGB", (100,100), "white")
        mask = Image.new("L", image.size, 255)
        for direction, point in zip(BLENDS, [(0,50),(50,0),(50,50),(25,0)]):
            result = render(image, mask, "Plain", "#ff0000", 100, 100, 0,
                            blend=(["#00ff00", "#0000ff"], direction))
            self.assertEqual(result.getpixel(point), (0,255,0))
        app = self.studio()
        app.selectbox[0].set_value("Dress").run()
        self.assertEqual([s.label for s in app.selectbox if s.label.endswith(" material")],
                         ["Top material"])
        app.checkbox(key="blend0").check().run()
        app.checkbox(key="third0").check().run()
        app.selectbox(key="direction0").set_value("Diagonal").run()
        self.assertFalse(app.exception)
        next(c for c in app.checkbox if c.label=="One-piece dress").uncheck().run()
        self.assertIn("Bottom material", [s.label for s in app.selectbox])

    def test_effects(self):
        sketch = sample()
        mask = silhouette(sketch, 175, 2)
        self.assertEqual(mask.getpixel((300, 380)), 255)
        self.assertEqual(mask.getpixel((15, 380)), 0)
        def preview(fabric, opacity=100, ruffles=50):
            return render(sketch, mask, fabric, "#ab3456", opacity, 100, ruffles)
        versions = [preview(name) for name in ("Cotton", "Silk", "Net")]
        self.assertEqual(len({v.tobytes() for v in versions}), 3)
        for version in versions:
            self.assertEqual(version.getpixel((15,380)), (255,255,255))
        self.assertEqual(preview("Net", 0), sketch)
        self.assertNotEqual(preview("Silk", ruffles=0), versions[1])

    def test_photo(self):
        from io import BytesIO
        from outfit import compose
        import numpy as np
        photo = Image.new("RGBA",(32,32),"red")
        photo.paste("blue",(16,0,32,32))
        im = Image.new("RGB",(120,120),"white")
        groups = np.indices((120,120))[0]//40
        for repeat in (True,False):
            styles = [("Plain","#000000",100,100,0,photo,repeat),None,None]
            out = compose(im,Image.new("L",im.size,255),groups,styles,render)
            self.assertEqual(out.crop((0,40,120,120)),im.crop((0,40,120,120)))
            self.assertEqual(out.getpixel((0,10)),(255,0,0))
            self.assertEqual(out.getpixel((115,10)),(0,0,255))
        data = BytesIO()
        photo.save(data,"PNG")
        app = self.studio()
        app.file_uploader[1].upload("print.png",data.getvalue(),"image/png").run()
        next(s for s in app.selectbox if s.label=="Pen fabric").set_value("1. print.png").run()
        self.assertFalse(app.exception)
        self.assertNotIn("Pen color",[c.label for c in app.color_picker])
        app.selectbox(key="pattern_target").set_value("Top / Shirt").run()
        app.button(key="apply_pattern").click().run()
        self.assertEqual(app.selectbox(key="picture0").value,"1. print.png")
        self.assertEqual(app.selectbox(key="material0").value,"Plain")
        self.assertFalse(app.exception)
        self.assertEqual(next(s for s in app.selectbox if s.label=="Bottom picture").value,"No picture")
        self.assertTrue(any(c.label=="Repeat pattern" for c in app.checkbox))

        app.slider(key="scale0").set_value(145).run()
        self.assertEqual(app.selectbox(key="picture0").value,"1. print.png")
        self.assertTrue(app.checkbox(key="enabled0").value)
        self.assertTrue(app.checkbox(key="repeat0").value)
        app.selectbox(key="pattern_target").set_value("Whole outfit").run()
        app.button(key="apply_pattern").click().run()
        self.assertFalse(app.exception)
        for i in [0,1,2]:
            self.assertEqual(app.selectbox(key=f"picture{i}").value,"1. print.png")

    def test_layers(self):
        from layers import design, LAYERS, train, predict
        from outfit import panels
        import numpy as np
        for name, layer in LAYERS.items():
            sketch, truth = design(name,seed=0)
            mask = silhouette(sketch,175,2)
            ids = panels(sketch,mask,175,2)
            groups = predict(ids,mask,train(name),(0,100))
            self.assertTrue({0,2,layer}.issubset(np.unique(groups)))
            self.assertGreater(np.mean(groups[ids>0]==truth[ids>0]),.9)
        app = self.studio()
        app.selectbox[0].set_value("Jacket & tie").run()
        self.assertFalse(app.exception)
        self.assertTrue(any(s.label=="Jacket material" for s in app.selectbox))

    def test_coloured_illustration(self):
        from detect import dress_mask
        from io import BytesIO
        im = Image.new("RGB",(180,240),"#faf8ef")
        ImageDraw.Draw(im).polygon([(60,25),(120,25),(110,95),(150,220),
                                    (30,220),(70,95)],fill="#153287")
        mask = dress_mask(im)
        self.assertEqual(mask.getpixel((90,150)),255)
        self.assertEqual(mask.getpixel((8,100)),0)
        self.assertIsNone(dress_mask(Image.new("RGB",(1,20))))
        buf = BytesIO()
        im.save(buf,"PNG")
        app = self.studio()
        app.file_uploader[0].upload("blue.png",buf.getvalue(),"image/png").run()
        for option in ("Coloured illustration","One-piece dress"):
            next(c for c in app.checkbox if c.label==option).check().run()
            self.assertFalse(app.exception)
            self.assertIn("Top material",[s.label for s in app.selectbox])
        self.assertNotIn("Bottom material",[s.label for s in app.selectbox])

    def test_framed_sketch(self):
        from fabric import ignore_frame
        from outfit import menswear
        image = menswear()
        d = ImageDraw.Draw(image)
        d.rectangle((0,0,599,699), outline="black", width=2)
        d.rectangle((0,0,599,15),fill="black")
        d.rectangle((0,692,599,699),fill="black")
        self.assertEqual(silhouette(image,175,2).getpixel((40,300)),255)
        clean = ignore_frame(image,175)
        mask = silhouette(clean,175,2)
        self.assertEqual(mask.getpixel((40,300)),0)
        self.assertEqual(mask.getpixel((260,200)),255)
        self.assertEqual(mask.getpixel((250,500)),255)
        result = render(image,mask,"Plain","#008899",100,100,0)
        self.assertEqual(result.crop((0,0,50,700)),image.crop((0,0,50,700)))
        self.assertIsNot(ignore_frame(image,175),image)
        unframed = menswear()
        self.assertIs(ignore_frame(unframed,175),unframed)

    def test_cropped_colour(self):
        from detect import dress_mask
        im = Image.new("RGB",(200,300),"ivory")
        ImageDraw.Draw(im).polygon([(80,5),(120,5),(110,70),(199,299),(0,299),(90,70)],fill="#8035a8")
        mask = dress_mask(im)
        self.assertIsNotNone(mask)
        for pt in [(100,8),(100,100),(100,299),(10,297)]:
            self.assertEqual(mask.getpixel(pt),255)
        self.assertEqual(mask.getpixel((5,75)),0)
        self.assertIsNone(dress_mask(Image.new("RGB",(200,300),"white")))

    def test_open_skirt(self):
        from outfit import dress_mask
        im = Image.new("RGB",(200,300),"#f5f1df")
        draw = ImageDraw.Draw(im)
        draw.line([(10,299),(80,75),(65,10),(135,10),(120,75),(190,299)],"black",3)
        draw.line([(80,75),(120,75)],"black",3)
        draw.line([(80,75),(65,299)],"black",3)
        draw.rectangle((3,100,12,115),outline="black",width=2)
        mask = silhouette(im,175,2)
        self.assertLess(mask.getpixel((100,230)),10)
        fixed = dress_mask(im,mask,175,2)
        for pt in [(100,230),(100,299),(74,280)]:
            self.assertGreater(fixed.getpixel(pt),245)
        for pt in [(8,108),(160,100),(15,240)]:
            self.assertLess(fixed.getpixel(pt),10)

    def test_gap(self):
        sketch = Image.new("RGB", (100,100), "white")
        self.assertIsNone(silhouette(sketch, 175, 2))
        pen = ImageDraw.Draw(sketch)
        pen.rectangle((20,20,80,80), outline="black")
        pen.point((50,20), fill="white")
        self.assertIsNone(silhouette(sketch, 175, 0))
        self.assertEqual(silhouette(sketch, 175, 2).getpixel((50,50)), 255)

    def test_app(self):
        app = self.studio()
        self.assertFalse(app.exception)
        for fabric in ["Net", "Cotton", "Silk"]:
            next(s for s in app.selectbox if s.label=="Top material").set_value(fabric).run()
            self.assertFalse(app.exception)
            self.assertFalse(app.warning)
        from io import BytesIO
        data = BytesIO()
        sample().save(data, "PNG")
        app.file_uploader[0].upload("dress.png", data.getvalue(), "image/png").run()
        self.assertFalse(app.exception)
        self.assertFalse(app.warning)
        self.assertIn("Uploaded sketch", [c.value for c in app.caption])


        next(t for t in app.toggle if t.label.startswith("Adjust waist")).set_value(True).run()
        app.multiselect[0].set_value([1]).run()

        next(s for s in app.selectbox if s.label=="Assign to").set_value("Uncolored").run()
        app.button[0].click().run()
        self.assertEqual(app.session_state["assignments"],{1:3})
        app.button[1].click().run()
        self.assertEqual(app.session_state["assignments"],{})
        self.assertFalse(app.exception)

    def test_outfit(self):
        import numpy as np
        from outfit import menswear, panels, waist, separate, compose, MATERIALS
        for image in (menswear(),sample()):
            mask = silhouette(image,175,2)
            labels = panels(image,mask,175,2)
            cuts = waist(image,mask)
            groups,_,_ = separate(mask,labels,cuts,{})
            self.assertEqual([groups[y,300] for y in (160,307 if cuts[0]>40 else 254,500)],[0,1,2])
            for part in range(3):
                styles = [None]*3
                styles[part] = ("Plain","#123456",100,100,0)
                out = compose(image,mask,groups,styles,render)
                changed = np.any(np.asarray(image)!=np.asarray(out),axis=2)
                self.assertTrue(changed.any())
                self.assertFalse(changed[groups!=part].any())
            custom = separate(mask,labels,cuts,{1:3})[0]
            self.assertTrue((custom[labels==1]==3).all())
            no_belt = separate(mask,labels,(45,45),{})[0]
            self.assertFalse((no_belt==1).any())
        patch = Image.new("RGB",(64,64),"white")
        region = Image.new("L",patch.size,255)
        self.assertEqual(len({render(patch,region,f,"#657432",100,100,0).tobytes() for f in MATERIALS}),12)

if __name__ == "__main__":
    unittest.main()






