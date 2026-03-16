# Copyright (c) 2026 Red Hat, Inc.
# All Rights Reserved.
#
#    Licensed under the Apache License, Version 2.0 (the "License"); you may
#    not use this file except in compliance with the License. You may obtain
#    a copy of the License at
#
#         http://www.apache.org/licenses/LICENSE-2.0
#
#    Unless required by applicable law or agreed to in writing, software
#    distributed under the License is distributed on an "AS IS" BASIS, WITHOUT
#    WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied. See the
#    License for the specific language governing permissions and limitations
#    under the License.
#
# Licensed under the Apache License, Version 2.0

from oslo_log import log as logging

from neutron.agent.ovn.extensions import extension_manager

LOG = logging.getLogger(__name__)

EXT_NAME = 'segment_bridge'


class SegmentBridgeExtension(extension_manager.OVNAgentExtension):
    """OVN agent extension for segment bridge management."""

    @property
    def name(self):
        return 'OVN Segment Bridge Extension'

    def initialize(self, *args):
        LOG.info('Initializing %s extension', EXT_NAME)

    def start(self):
        LOG.info('Starting %s extension', EXT_NAME)

    @property
    def ovs_idl_events(self):
        return []

    @property
    def nb_idl_tables(self):
        return []

    @property
    def nb_idl_events(self):
        return []

    @property
    def sb_idl_tables(self):
        return []

    @property
    def sb_idl_events(self):
        return []
