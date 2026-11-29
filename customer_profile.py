"""Customer profile routes using the existing authenticated Flask session."""
import os
from io import BytesIO
from uuid import UUID
import requests
from supabase_http import supabase_request
from PIL import Image, ImageOps
from flask import g, session, request, render_template, redirect, url_for, flash, Response, abort


def init_profile(app):
    base = os.environ['SUPABASE_URL'].rstrip('/')
    key = os.environ['SUPABASE_PUBLISHABLE_KEY']

    def call(method, path, **kwargs):
        headers = {'apikey': key, 'Authorization': 'Bearer ' + session['access_token']}
        headers.update(kwargs.pop('headers', {}))
        return supabase_request(method, base + path, headers=headers, timeout=15, allow_redirects=False, **kwargs)

    def path():
        return str(UUID(g.customer['id'])) + '/avatar.webp'

    def count(table, params):
        r = call('GET', '/rest/v1/' + table, params=params,
                 headers={'Prefer': 'count=exact', 'Range': '0-0'})
        if r.status_code not in (200, 206, 416):
            raise ValueError('Statistics unavailable')
        return int(r.headers['Content-Range'].split('/')[-1])

    @app.get('/profile')
    def customer_profile():
        if not g.customer:
            return redirect(url_for('customer_login'))
        joined = 'Unavailable'; stats = None
        try:
            r = call('GET', '/auth/v1/user'); r.raise_for_status()
            joined = r.json().get('created_at', '')[:10] or 'Unavailable'
            stats = [count('shopping_trips', {'select':'id','status':'eq.completed'}),
                     count('shopping_items', {'select':'id,shopping_trips!inner(status)','shopping_trips.status':'eq.completed','collected':'eq.true'}),
                     count('shopping_trips', {'select':'id','status':'eq.active'})]
        except (requests.RequestException, ValueError, KeyError):
            pass
        return render_template('customer_profile.html', joined=joined, stats=stats)

    @app.post('/profile/name')
    def profile_name():
        name = request.form.get('name','').strip()
        if not 1 <= len(name) <= 80:
            flash('Enter a name between 1 and 80 characters.', 'error')
        else:
            try:
                r = call('PUT','/auth/v1/user',json={'data':{'name':name}}); r.raise_for_status()
                flash('Your name has been updated.', 'success')
            except requests.RequestException:
                flash('Unable to update your name. Try again.', 'error')
        return redirect(url_for('customer_profile'))

    @app.get('/profile/avatar')
    def profile_avatar():
        try:
            r = call('GET','/storage/v1/object/authenticated/avatars/'+path())
            if r.ok and len(r.content) <= 2*1024*1024 and r.headers.get('Content-Type','').split(';')[0]=='image/webp':
                return Response(r.content, mimetype='image/webp', headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})
        except requests.RequestException:
            pass
        abort(404)

    @app.post('/profile/avatar')
    def profile_upload():
        try:
            if request.content_length and request.content_length > 2*1024*1024+65536:
                raise ValueError('Choose an image smaller than 2 MB.')
            file = request.files.get('avatar')
            if not file:
                raise ValueError('Choose a photo first.')
            raw = file.stream.read(2*1024*1024+1)
            if len(raw)>2*1024*1024:
                raise ValueError('Choose an image smaller than 2 MB.')
            with Image.open(BytesIO(raw)) as img:
                if img.format not in ('JPEG','PNG','WEBP') or img.width*img.height>16000000:
                    raise ValueError('Choose a JPEG, PNG or WebP image under 16 megapixels.')
                photo = ImageOps.exif_transpose(img).convert('RGB')
                photo.thumbnail((512,512))
                out = BytesIO(); photo.save(out,format='WEBP',quality=85)
            r = call('POST','/storage/v1/object/avatars/'+path(),data=out.getvalue(),headers={'Content-Type':'image/webp','x-upsert':'true','Cache-Control':'max-age=0'})
            r.raise_for_status(); flash('Profile photo updated.', 'success')
        except ValueError as e:
            flash(str(e),'error')
        except (OSError, Image.DecompressionBombError):
            flash('Invalid or oversized image. Choose another photo.','error')
        except requests.RequestException:
            flash('Unable to upload photo. Try again.','error')
        return redirect(url_for('customer_profile'))

    @app.post('/profile/avatar/remove')
    def profile_remove():
        try:
            r = call('DELETE','/storage/v1/object/avatars',json={'prefixes':[path()]}); r.raise_for_status()
            flash('Profile photo removed.','success')
        except requests.RequestException:
            flash('Unable to remove photo. Try again.','error')
        return redirect(url_for('customer_profile'))

    @app.post('/profile/password')
    def profile_password():
        current = request.form.get('current',''); new = request.form.get('password','')
        if not 1 <= len(current) <= 128 or not 12 <= len(new) <= 128 or new != request.form.get('confirm') or current == new:
            flash('Enter your current password and a different matching new password (12–128 characters).','error')
            return redirect(url_for('customer_profile'))
        try:
            r = call('PUT','/auth/v1/user',json={'password':new,'current_password':current})
            if not r.ok:
                flash('Password not changed. Check your current password and password requirements. You may need to sign in again.','error')
                return redirect(url_for('customer_profile'))
            try:
                call('POST','/auth/v1/logout?scope=local',json={})
            except requests.RequestException:
                pass
            session.clear()
            return redirect(url_for('customer_login'))
        except requests.RequestException:
            flash('Password service unavailable. Try again.','error')
            return redirect(url_for('customer_profile'))
