import os
bind = '0.0.0.0:' + os.getenv('PORT', '8000')
workers = 1
threads = 1
timeout = 90
accesslog = '-'
errorlog = '-'
