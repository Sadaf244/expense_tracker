from manim import *

class CircleToSquare(Scene):
    def construct(self):
        circle = Circle(radius=1.5, color=BLUE, fill_opacity=0.5)
        square = Square(side_length=3, color=GREEN, fill_opacity=0.5)

        self.play(Create(circle))
        self.wait(0.5)
        self.play(Transform(circle, square), run_time=2)
        self.wait(1)
