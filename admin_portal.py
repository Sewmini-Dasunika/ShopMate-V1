"""Administrator catalog management using user JWT and RLS."""
import os
import uuid
import requests
from supabase_http import supabase_request
from cloud_catalog import invalidate_catalog
from flask import g, session, request, render_template, jsonify, abort


def init_admin(app):
    def rest(method, path, **kwargs):
        return supabase_request(method, os.environ['SUPABASE_URL'].rstrip('/')+'/rest/v1/'+path,
            headers={'apikey':os.environ['SUPABASE_PUBLISHABLE_KEY'], 'Authorization':'Bearer '+session['access_token'], 'Prefer':'return=representation'}, timeout=10, allow_redirects=False, **kwargs)

    def is_admin():
        if not getattr(g,'customer',None) or not session.get('access_token'):
            return False
        r=rest('POST','rpc/is_admin',json={})
        r.raise_for_status()
        return r.json() is True

    @app.get('/admin')
    def admin_dashboard():
        try:
            if not is_admin(): abort(403)
            return render_template('admin.html')
        except requests.RequestException:
            return 'Administrator verification unavailable.',503

    @app.get('/api/admin/status')
    def admin_status():
        try: return jsonify(admin=is_admin())
        except requests.RequestException: return jsonify(admin=False),503

    @app.route('/api/admin/catalog',methods=['GET','POST'])
    def admin_catalog():
        try:
            if not is_admin(): return jsonify(error='Administrator access required.'),403
            tables={'products':'id,name,shelf_id,is_available,icon,brand,product_type,package_size,package_unit,measure_kind','shelves':'id,shelf_number,category,description','product_synonyms':'id,product_id,synonym'}
            if request.method=='GET':
                result={}
                for table,select in tables.items():
                    rows=[]
                    for offset in range(0,100000,500):
                        r=rest('GET',table,params={'select':select,'order':'id.asc','limit':500,'offset':offset});r.raise_for_status(); batch=r.json();rows.extend(batch)
                        if len(batch)<500: break
                    else: return jsonify(error='Catalog too large.'),503
                    result[table]=rows
                return jsonify(result)
            data=request.get_json(silent=True)
            if not isinstance(data,dict): return jsonify(error='Invalid request.'),400
            table=data.get('table'); action=data.get('action'); values=data.get('values',{})
            if table not in tables or action not in ('create','update','delete') or not isinstance(values,dict): return jsonify(error='Invalid operation.'),400
            params={}
            if action!='create': params={'id':'eq.'+str(uuid.UUID(str(data.get('id'))))}
            clean={}
            if action!='delete':
                if table=='products':
                    name=str(values['name']).strip().lower(); icon=str(values.get('icon','🛒')).strip()
                    if not name or len(name)>100 or not icon or len(icon)>20 or type(values['is_available']) is not bool: raise ValueError()
                    clean={'name':name,'icon':icon,'shelf_id':str(uuid.UUID(values['shelf_id'])),'is_available':values['is_available']}
                    for field in ('brand','product_type','package_size','package_unit','measure_kind'):
                        if field in values:
                            value = str(values[field]).strip().lower()
                            if len(value)>100 or (field=='package_unit' and value not in ('','bottle','packet','unit')) or (field=='measure_kind' and value not in ('','mass','volume','count')): raise ValueError()
                            clean[field]=value
                elif table=='shelves':
                    n=int(values['shelf_number']); category=str(values['category']).strip(); desc=str(values.get('description','')).strip()
                    if not 1<=n<=9999 or not category or len(category)>100 or len(desc)>500: raise ValueError()
                    clean={'shelf_number':n,'category':category,'description':desc}
                else:
                    synonym=str(values['synonym']).strip().lower()
                    if not synonym or len(synonym)>100: raise ValueError()
                    clean={'synonym':synonym,'product_id':str(uuid.UUID(values['product_id']))}
            r=rest({'create':'POST','update':'PATCH','delete':'DELETE'}[action],table,params=params,**({'json':clean} if action!='delete' else {}))
            if not r.ok: return jsonify(error='Operation rejected. Check duplicate names, linked products or permissions.'),409 if r.status_code==409 else 400
            invalidate_catalog()
            if not r.json(): return jsonify(error='No record changed.'),409
            return jsonify(ok=True)
        except (ValueError,KeyError,TypeError): return jsonify(error='Check the supplied values.'),400
        except requests.RequestException: return jsonify(error='Database unavailable. Please retry.'),503
