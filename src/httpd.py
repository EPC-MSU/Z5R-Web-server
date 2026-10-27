#!/usr/bin/env python
# -*- coding: utf-8 -*-

from http.server import BaseHTTPRequestHandler, HTTPServer
import cgi
import json
import time
import logging
import z5r
import base64
import os
from urllib.parse import urlparse, parse_qs


MAXIMUM_POST_LENGTH = 2000
TCP_PORT = 80


z5r_dict = dict()
auth = ""


class HTTPRequestHandler(BaseHTTPRequestHandler):

    def __init__(self, *args, **kwargs):
        self._auth = base64.b64encode(auth.encode()).decode()
        super().__init__(*args, **kwargs)

    def do_HEAD(self):  # noqa
        self.send_response(200)
        self.send_header("Content-type", "text/html")
        self.end_headers()

    def do_AUTHHEAD(self):  # noqa
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="Z5R Web control page"')
        self.send_header("Content-type", "text/html")
        self.end_headers()

    def _reply_page_and_headers(self, path, query):
        if path == "/control":
            # Handle an action if any
            z5r.action_handler(query, z5r_dict)
            # Display control page
            answer = z5r.get_page(z5r_dict)
        elif path == "/" or path == "" or path == "/attendance":
            answer = z5r.get_attendance_page()
        elif path == "/users":
            # Handle an action if any
            z5r.users_handler(query, z5r_dict)
            # Display control page
            answer = z5r.get_users_page()
        elif path == "/attendance_filter":
            answer = z5r.get_attendance_filter_page(query)
        else:
            raise ValueError("Path not found.")

        self.do_HEAD()
        answer = z5r.inject_top_bar(answer)
        self.wfile.write(answer.encode("utf-8"))

    def do_GET(self):  # noqa
        if self.headers.get("Authorization") is None:
            self.do_AUTHHEAD()
            self.wfile.write(b"no auth header received")
        elif self.headers.get("Authorization") == "Basic " + self._auth:
            # Parse and process parameters in URL
            parsed = urlparse(self.path)
            try:
                self._reply_page_and_headers(parsed.path, parse_qs(parsed.query, keep_blank_values=True))
            except ValueError:
                self.send_error(404, "Not found")
                self.end_headers()
                return
        else:
            self.do_AUTHHEAD()
            self.wfile.write(self.headers.get("Authorization").encode("utf-8"))
            self.wfile.write(b" not authenticated")

    def do_POST(self):  # noqa
        parsed = urlparse(self.path)
        if parsed.path == "/connect":
            # Length must not exceed MAXIMUM_POST_LENGTH
            msg_len = int(self.headers.get("Content-Length"))
            if msg_len > MAXIMUM_POST_LENGTH:
                logging.error(self.headers.get("User-Agent", failobj="User-Agent not found")
                              + " sent POST request with length more than {}.".format(MAXIMUM_POST_LENGTH))
                self.send_error(400, "Bad Request")

            msg = self.rfile.read(msg_len)
            logging.debug("Received: {}".format(msg))

            # Did we receive a correct JSON
            try:
                jsn = json.loads(msg)
            except ValueError:
                logging.error(self.headers.get("User-Agent", failobj="User-Agent not found") +
                              " sent POST request that is not a JSON object.")
                self.send_error(400, "Bad Request")
                return

            sn = int(jsn.get("sn"))
            device_type = jsn.get("type")
            messages = jsn.get("messages")
            logging.debug('A request with serial number {} and device type {}'
                          ' was received with {} messages.'.format(sn, device_type, len(messages)))

            if sn not in z5r_dict:
                z5r_dict[sn] = z5r.Z5RWebController(sn)
                z5r_dict[sn].set_active()

            for msg_json in messages:
                req_id = msg_json.get("id")
                if req_id is None:
                    logging.error("No id in {} from {} sn {}. Skipping message.".format(msg_json, device_type, sn))
                    continue

                operation = msg_json.get("operation")  # Get operation type for processing
                if operation is None:  # No operation means it is an answer from Z5R
                    if msg_json.get("success") == 1:
                        logging.debug("Success from {} sn {} on request id {}.".format(device_type, sn, req_id))
                        z5r_dict[sn].success(req_id)
                    else:
                        logging.error("Unknown answer {} from {} sn {}.".format(msg_json, device_type, sn))

                elif operation == "power_on":  # Power on operation is sent to make initialization
                    # Logged as warning to get into z5r.log: shows controller restarts and firmware
                    logging.warning("Power on from {} sn {}: fw {} conn_fw {} active {} mode {} ip {}".format(
                        device_type, sn, msg_json.get("fw"), msg_json.get("conn_fw"), msg_json.get("active"),
                        msg_json.get("mode"), msg_json.get("controller_ip")))
                    z5r_dict[sn].power_on_handler(msg_json, req_id)
                    # Response is not required

                elif operation == "ping":  # Periodical signal to request data from server
                    logging.debug('Ping from {} sn {} received.'.format(device_type, sn))
                    z5r_dict[sn].ping_handler(msg_json, req_id)
                    # Response is a list of messages

                elif operation == 'check_access':  # Pass/block check for online server mode only
                    logging.debug('Check access from {} sn {} received.'.format(device_type, sn))
                    z5r_dict[sn].check_access_handler(msg_json, req_id)
                    # Must respond

                elif operation == 'events':
                    logging.debug('Events from {} sn {} received.'.format(device_type, sn))
                    z5r_dict[sn].events_handler(msg_json.get('events'), req_id)
                    # Must respond

                else:
                    logging.error('Unknown operation {} from {} sn {}'.format(operation, device_type, sn))

            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            answer = '{"date":"%s","interval":%d,"messages":%s}' % (
                time.strftime('%Y-%m-%d %H:%M:%S'),
                z5r_dict[sn].get_interval(),
                json.dumps(z5r_dict[sn].get_messages(max_size=1500))
            )
            answer = answer.encode('utf-8')
            logging.debug('Sent: {}'.format(answer))
            self.wfile.write(answer)
        else:
            ctype, pdict = cgi.parse_header(self.headers.get('content-type'))
            if ctype == 'multipart/form-data':
                postvars = cgi.parse_multipart(self.rfile, pdict)
            elif ctype == 'application/x-www-form-urlencoded':
                length = int(self.headers.get('content-length'))
                postvars = parse_qs(self.rfile.read(length).decode('utf-8'), keep_blank_values=True)
            else:
                postvars = {}
            try:
                self._reply_page_and_headers(parsed.path, postvars)
            except ValueError:
                self.send_error(404, 'Not found')
                self.end_headers()
                return


def _check_create_db():
    return z5r.check_create_db_z5r()


def run():
    try:
        logging.basicConfig(filename='service_data/z5r.log', level=logging.WARNING,
                            format='%(asctime)s %(levelname)s %(message)s')
    except FileNotFoundError as e:
        print(e)
        print('There is no service_data folder in the root of the service folder. '
              'It seems that you are not using docker-compose.yaml configuration. '
              'Docker-compose sets working directory in the root of the repository and '
              'mount a volume for user data in the service_data folder.\n'
              'If you want to run just Dockerfile, you can create service_data folder yourself. '
              'If you want to run outside of a container then run python from the root folder like this:\n'
              'python3 src/httpd.py')
        exit(1)

    # Check and prepare service data folder
    if not os.path.isdir('service_data'):
        os.mkdir('service_data', 0o777)
    # Check and prepare auth file
    if not os.path.isfile('service_data/auth'):
        auth_file = open('service_data/auth', 'w')
        auth_file.write('z5r:im_mellon')
        auth_file.close()

    auth_file = open('service_data/auth', 'r')
    global auth
    auth = auth_file.read().strip()  # strip from spaces and end of line
    auth_file.close()

    if not _check_create_db():
        print('Could neither connect to z5r database nor create z5r schema! Check your mysql connection parameters. '
              'Exit now...')
        exit(2)

    logging.info('http server is starting...')
    server_address = ('0.0.0.0', TCP_PORT)
    httpd = HTTPServer(server_address, HTTPRequestHandler)
    logging.info('http server is running...')
    httpd.serve_forever()


if __name__ == '__main__':
    run()
