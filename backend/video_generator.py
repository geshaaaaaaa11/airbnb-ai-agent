import os
import json
import requests
import random
import time
from typing import List
from gtts import gTTS
from moviepy import (
    ImageClip,
    AudioFileClip,
    CompositeVideoClip,
    VideoClip,
    concatenate_videoclips,
)
from moviepy.video.VideoClip import ColorClip
from PIL import Image, ImageDraw, ImageFont
import numpy as np

# Ensure working directories
os.makedirs("uploads/images", exist_ok=True)
os.makedirs("uploads/videos", exist_ok=True)
os.makedirs("uploads/audio", exist_ok=True)


class VideoGenerator:
    _font_cache = None

    def __init__(self, openai_api_key: str = ""):
        self.openai_api_key = openai_api_key
        # Cache font loading at initialization to avoid repeated disk reads
        if VideoGenerator._font_cache is None:
            font_size = 56
            try:
                VideoGenerator._font_cache = ImageFont.truetype(
                    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", font_size
                )
            except Exception:
                try:
                    VideoGenerator._font_cache = ImageFont.truetype("Arial", font_size)
                except Exception:
                    VideoGenerator._font_cache = ImageFont.load_default()

    def generate_script_and_subtitles(
        self, title: str, host_name: str, location: str
    ) -> List[dict]:
        """
        Uses OpenAI or a default creative script generation to create custom promo video segments.
        Each segment contains: image_index, text (subtitle), and duration.
        """
        # If OpenAI key is present, we can fetch from OpenAI. Otherwise use a beautiful default.
        if self.openai_api_key:
            try:
                from openai import OpenAI

                client = OpenAI(api_key=self.openai_api_key)
                prompt = (
                    f"Create a 15-second promotional video script for an Airbnb listing titled '{title}' in {location} hosted by {host_name}.\n"
                    f"Break down the script into exactly 4 segments. For each segment, provide a short, catchy, action-oriented text in Russian "
                    f"and specify a duration (3 to 4 seconds). Output strictly as a JSON array of objects with keys 'text' and 'duration'.\n"
                    f"Keep texts friendly, engaging, focusing on booking and luxury."
                )
                response = client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=[{"role": "user", "content": prompt}],
                    response_format={"type": "json_object"},
                )
                data = json.loads(response.choices[0].message.content)
                segments = data.get("segments", data.get("script", []))
                if segments:
                    return segments
            except Exception as e:
                print(
                    f"Error calling OpenAI for video script, using default script: {e}"
                )

        # High-quality dynamic Russian script segments
        return [
            {"text": f"Добро пожаловать в потрясающий {title}!", "duration": 4.0},
            {"text": f"Идеальное место для отдыха в {location}.", "duration": 3.5},
            {"text": f"Комфорт, стиль и незабываемые виды.", "duration": 3.5},
            {"text": f"Бронируйте прямо сейчас у {host_name}!", "duration": 4.0},
        ]

    def download_image(self, url: str, index: int) -> str:
        """
        Downloads a remote image to a local temp file.
        """
        try:
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            }
            res = requests.get(url, headers=headers, timeout=10)
            if res.status_code == 200:
                path = f"uploads/images/temp_{index}_{int(time.time())}.jpg"
                with open(path, "wb") as f:
                    f.write(res.content)
                return path
        except Exception as e:
            print(f"Error downloading image from {url}: {e}")
        return ""

    def generate_speech(self, text: str, index: int) -> str:
        """
        Generates TTS audio file for the script segment using gTTS.
        """
        try:
            path = f"uploads/audio/speech_{index}_{int(time.time())}.mp3"
            tts = gTTS(text=text, lang="ru")
            tts.save(path)
            return path
        except Exception as e:
            print(f"Error generating Speech: {e}")
            return ""

    def create_text_image(
        self, text: str, width: int = 1080, height: int = 1920
    ) -> Image.Image:
        """
        Creates a transparent overlay image with beautifully styled Russian subtitles
        suitable for vertical 9:16 mobile videos.
        """
        img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        # Use cached font to avoid repeated disk reads
        font = VideoGenerator._font_cache or ImageFont.load_default()

        # Let's wrap the text nicely
        words = text.split()
        lines = []
        current_line = []
        for word in words:
            if len(" ".join(current_line + [word])) * 20 > width - 100:
                lines.append(" ".join(current_line))
                current_line = [word]
            else:
                current_line.append(word)
        if current_line:
            lines.append(" ".join(current_line))

        full_text = "\n".join(lines)

        # Draw background banner at the bottom third of the vertical screen
        banner_height = len(lines) * 80 + 40
        banner_y = int(height * 0.75)

        # Semi-transparent dark banner background for high readability
        draw.rectangle(
            [(40, banner_y), (width - 40, banner_y + banner_height)],
            fill=(0, 0, 0, 180),
        )

        # Draw Text with beautiful shadow/border
        text_y = banner_y + 20
        for line in lines:
            # Simple text alignment using draw.text
            text_x = int((width - len(line) * 28) / 2)  # simplified centering
            if text_x < 60:
                text_x = 60

            # Draw shadow
            draw.text((text_x + 3, text_y + 3), line, fill=(0, 0, 0, 255), font=font)
            # Draw white main text
            draw.text(
                (text_x, text_y), line, fill=(255, 235, 59, 255), font=font
            )  # Beautiful Gold/Yellow
            text_y += 75

        return img

    def create_video_clip_from_image(
        self, image_path: str, duration: float, subtitle_text: str, index: int
    ) -> ImageClip:
        """
        Processes listing image, crops to vertical 9:16 aspect ratio, pre-composites
        styled Russian subtitles directly onto the image with Pillow (alpha_composite),
        and loads into ImageClip using an in-memory NumPy RGB array. This avoids all
        intermediate disk writes/reads and bypasses frame-by-frame MoviePy alpha blending.
        """
        target_w = 1080
        target_h = 1920

        try:
            # Crop/Resize image to vertical 9:16
            with Image.open(image_path) as img:
                # Calculate coordinates for central crop to 9:16 ratio
                w, h = img.size
                target_ratio = target_w / target_h
                current_ratio = w / h

                if current_ratio > target_ratio:
                    # Too wide, crop sides
                    new_w = int(h * target_ratio)
                    offset = (w - new_w) // 2
                    cropped = img.crop((offset, 0, offset + new_w, h))
                else:
                    # Too tall, crop top/bottom
                    new_h = int(w / target_ratio)
                    offset = (h - new_h) // 2
                    cropped = img.crop((0, offset, w, offset + new_h))

                resized = cropped.resize((target_w, target_h), Image.Resampling.LANCZOS)

                # Convert resized to RGBA to perform alpha composite
                resized_rgba = resized.convert("RGBA")

                # Generate subtitle overlay as transparent RGBA image
                sub_img = self.create_text_image(subtitle_text, target_w, target_h)

                # Pre-composite the subtitle overlay directly onto the resized image
                composited_rgba = Image.alpha_composite(resized_rgba, sub_img)

                # Convert to RGB and then to numpy array for ImageClip
                composited_rgb = composited_rgba.convert("RGB")
                numpy_array = np.array(composited_rgb)

                # Load directly from in-memory numpy array, avoiding any disk write/read
                clip = ImageClip(numpy_array).with_duration(duration)
                return clip
        except Exception as e:
            print(f"Error creating video clip from image: {e}")
            # Fallback color clip
            return ColorClip(
                size=(target_w, target_h), color=(30, 30, 30), duration=duration
            )

    def generate_promo_video(
        self,
        airbnb_id: str,
        title: str,
        host_name: str,
        location: str,
        image_urls_str: str,
    ) -> str:
        """
        Full video production pipeline. Combines script writing, downloading images,
        TTS vocal generation, subtitle creation, and video synthesis using MoviePy.
        """
        print(f"Starting vertical promo video generation for listing: {title}")

        script = self.generate_script_and_subtitles(title, host_name, location)
        image_urls = [u.strip() for u in image_urls_str.split(",") if u.strip()]

        # Default scenic images if listing has no images
        if not image_urls:
            image_urls = [
                "https://images.unsplash.com/photo-1502672260266-1c1ef2d93688?w=800",
                "https://images.unsplash.com/photo-1522771739844-6a9f6d5f14af?w=800",
                "https://images.unsplash.com/photo-1493809842364-78817add7ffb?w=800",
                "https://images.unsplash.com/photo-1560448204-e02f11c3d0e2?w=800",
            ]

        clips = []
        speech_clips = []

        try:
            # Concurrent image downloading using ThreadPoolExecutor for massive speedup
            from concurrent.futures import ThreadPoolExecutor

            download_targets = []
            for i, segment in enumerate(script):
                img_url = image_urls[i % len(image_urls)]
                download_targets.append((img_url, i))

            def download_worker(target):
                url, idx = target
                local_path = self.download_image(url, idx)
                if not local_path:
                    # Fallback solid color image
                    local_path = f"uploads/images/solid_{idx}.png"
                    img = Image.new("RGB", (1080, 1920), color=(18, 18, 18))
                    img.save(local_path)
                return idx, local_path

            local_images = {}
            max_workers = max(1, len(download_targets))
            with ThreadPoolExecutor(max_workers=max_workers) as executor:
                download_results = list(executor.map(download_worker, download_targets))

            for idx, path in download_results:
                local_images[idx] = path

            # Generate video segments using downloaded files
            for i, segment in enumerate(script):
                local_img = local_images[i]

                segment_duration = segment.get("duration", 3.5)
                sub_text = segment.get("text", "")

                # Create the Video Clip with subtitles
                clip = self.create_video_clip_from_image(
                    local_img, segment_duration, sub_text, i
                )

                # Generate Speech TTS
                speech_path = self.generate_speech(sub_text, i)
                if speech_path:
                    try:
                        speech_clip = AudioFileClip(speech_path)
                        # Speed up / fit audio to the segment duration if needed
                        if speech_clip.duration > segment_duration:
                            segment_duration = speech_clip.duration + 0.5
                            clip = clip.with_duration(segment_duration)
                        speech_clips.append(
                            speech_clip.with_start(sum(c.duration for c in clips))
                        )
                    except Exception as audio_err:
                        print(f"Error loading speech audio: {audio_err}")

                clips.append(clip)

            # Concatenate video clips
            final_video_clip = concatenate_videoclips(clips, method="compose")

            # Set speech audio tracks
            if speech_clips:
                from moviepy.audio.AudioClip import CompositeAudioClip

                composite_audio = CompositeAudioClip(speech_clips)
                final_video_clip = final_video_clip.with_audio(composite_audio)

            # Output filepath
            output_filename = f"promo_{airbnb_id}_{int(time.time())}.mp4"
            output_filepath = os.path.join("uploads/videos", output_filename)

            # Write video file using optimized settings for mobile/web
            final_video_clip.write_videofile(
                output_filepath, fps=24, codec="libx264", audio_codec="aac", logger=None
            )

            # Close all resources to prevent locking
            final_video_clip.close()
            for c in clips:
                c.close()
            for s in speech_clips:
                s.close()

            print(f"Successfully generated vertical promo video at: {output_filepath}")
            return output_filepath

        except Exception as e:
            print(f"Failed to generate promo video: {e}")
            return ""


if __name__ == "__main__":
    vg = VideoGenerator()
    test_img = "https://images.unsplash.com/photo-1502672260266-1c1ef2d93688?w=800"
    path = vg.generate_promo_video(
        "test_id", "Уютный лофт в Майами", "Екатерина", "Майами", test_img
    )
    print(f"Test compilation path: {path}")
