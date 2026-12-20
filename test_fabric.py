import unittest

from PIL import Image, ImageDraw
from streamlit.testing.v1 import AppTest

from fabric import render, sample, silhouette


class FabricTests(unittest.TestCase):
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
        app = AppTest.from_file("app.py",default_timeout=30).run()
        app.file_uploader[1].upload("print.png",data.getvalue(),"image/png").run()
        next(s for s in app.selectbox if s.label=="Top picture").select_index(1).run()
        self.assertFalse(app.exception)
        self.assertEqual(next(s for s in app.selectbox if s.label=="Bottom picture").value,"No picture")
        self.assertTrue(any(c.label=="Repeat pattern" for c in app.checkbox))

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
        app = AppTest.from_file("app.py",default_timeout=30).run()
        app.selectbox[0].set_value("Jacket & tie").run()
        self.assertFalse(app.exception)
        self.assertTrue(any(s.label=="Jacket material" for s in app.selectbox))

    def test_gap(self):
        sketch = Image.new("RGB", (100,100), "white")
        self.assertIsNone(silhouette(sketch, 175, 2))
        pen = ImageDraw.Draw(sketch)
        pen.rectangle((20,20,80,80), outline="black")
        pen.point((50,20), fill="white")
        self.assertIsNone(silhouette(sketch, 175, 0))
        self.assertEqual(silhouette(sketch, 175, 2).getpixel((50,50)), 255)

    def test_app(self):
        app = AppTest.from_file("app.py", default_timeout=30).run()
        self.assertFalse(app.exception)
        for fabric in ["Net", "Cotton", "Silk"]:
            app.selectbox[1].set_value(fabric).run()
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






