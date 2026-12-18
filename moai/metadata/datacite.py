from lxml.builder import ElementMaker

from moai.utils import get_moai_log

XSI_NS = 'http://www.w3.org/2001/XMLSchema-instance'
XML_NS = 'https://www.w3.org/TR/xml-names/'


class DataCite(object):
    """The standard Datacite.

    It is registered under the name 'datacite'
    """

    def __init__(self, prefix, config, db):
        self.prefix = prefix
        self.config = config
        self.db = db

        self.ns = {'datacite': 'http://datacite.org/schema/kernel-4',
                   'oai_datacite': 'http://datacite.org/schema/kernel-4',
                   'xml': XML_NS}
        self.schemas = {'datacite': 'http://schema.datacite.org/meta/kernel-4/metadata.xsd',
                        'oai_datacite': 'http://schema.datacite.org/meta/kernel-4/metadata.xsd'}

    def get_namespace(self):
        return self.ns[self.prefix]

    def get_schema_location(self):
        return self.schemas[self.prefix]

    def __call__(self, element, metadata):
        try:
            if 'metadata' in metadata.record['metadata']:
                data = metadata.record['metadata']['metadata']
            else:
                data = metadata.record['metadata']
        except KeyError:
            get_moai_log().error("Could not find metadata for " + str(metadata.record))
            return

        # TODO: is deze nog nodig?
        DATACITE = ElementMaker(namespace=self.ns['datacite'],
                                nsmap=self.ns)
        NONE = DATACITE  # ElementMaker('', nsmap = self.ns)

        datacite = NONE.resource()
        datacite.attrib['{%s}schemaLocation' % XSI_NS] = '%s %s' % (
            self.ns['datacite'],
            self.schemas['datacite'])

        # Language
        try:
            language = data['Language'][0:2]
        except (IndexError, KeyError):
            language = 'en'  # Default language hardcoded for now
            pass

        # Identifier DOI
        try:
            identifier = NONE.identifier(data['System']['Persistent_Identifier_Datapackage']['Identifier'])
            identifier.attrib['identifierType'] = "DOI"
            datacite.append(identifier)
        except (IndexError, KeyError):
            pass

        # Creators
        try:
            creators = NONE.creators()

            creator_list = data['Creator']
            if not isinstance(creator_list, list):
                creator_list = [creator_list]

            for dccreator in creator_list:
                creator = NONE.creator()

                name = dccreator['Name']['Given_Name'] + ' ' + dccreator['Name']['Family_Name']
                creator.append(NONE.creatorName(name))

                affiliation_list = dccreator['Affiliation']
                if not isinstance(affiliation_list, list):
                    affiliation_list = [affiliation_list]

                for affiliation in affiliation_list:
                    if isinstance(affiliation, dict):
                        creatorAffil = NONE.affiliation(affiliation['Affiliation_Name'])
                        if affiliation['Affiliation_Identifier']:
                            creatorAffil.attrib['affiliationIdentifier'] = affiliation['Affiliation_Identifier']
                            creatorAffil.attrib['affiliationIdentifierScheme'] = 'ROR'
                        else:
                            creatorAffil = NONE.affiliation(affiliation)
                        creator.append(creatorAffil)
                    else:
                        creator.append(NONE.affiliation(affiliation))

                idf_list = dccreator.get('Person_Identifier', [])
                if not isinstance(idf_list, list):
                    idf_list = [idf_list]
                for identifier in idf_list:
                    if 'Name_Identifier' in identifier:
                        nameIdf = NONE.nameIdentifier(identifier['Name_Identifier'])
                        if 'Name_Identifier_Scheme' in identifier:
                            nameIdf.attrib['nameIdentifierScheme'] = identifier['Name_Identifier_Scheme']
                        creator.append(nameIdf)

                creators.append(creator)
            datacite.append(creators)
        except KeyError:
            pass

        # Title
        try:
            titles = NONE.titles()
            title = NONE.title(data['Title'])
            title.attrib['{%s}lang' % XML_NS] = language
            titles.append(title)
            datacite.append(titles)
        except (IndexError, KeyError):
            pass

        # Publisher - hardcoded
        try:
            if data['Title']:
                datacite.append(NONE.publisher('Utrecht University'))
        except KeyError:
            pass

        # Publication year
        try:
            datacite.append(NONE.publicationYear(data['System']['Publication_Date'][0:4]))
        except KeyError:
            pass

        # Subjects divided in three steps: disciplines, tags and collection name!
        try:
            subjects = NONE.subjects()

            # Subjects - Disciplines
            list_subjects = data['Discipline']
            if not isinstance(list_subjects, list):
                list_subjects = [list_subjects]

            for subject in list_subjects:
                if subject is not None:
                    subjectNode = NONE.subject(subject)
                    subjectNode.attrib['subjectScheme'] = 'OECD FOS 2007'
                    subjects.append(subjectNode)

            datacite.append(subjects)

            # Subjects - Tags
            list_subjects = []
            if 'Tag' in data:
                list_subjects = data['Tag']
            elif 'Keyword' in data:
                list_subjects = data['Keyword']

            if not isinstance(list_subjects, list):
                list_subjects = [list_subjects]
            for subject in list_subjects:
                if subject is not None:
                    subjectNode = NONE.subject(subject)
                    subjectNode.attrib['subjectScheme'] = 'Keyword'
                    subjects.append(subjectNode)

            # Subjects - Collection name
            subjectNode = NONE.subject(data['Collection_Name'])
            subjectNode.attrib['subjectScheme'] = 'collection'
            subjects.append(subjectNode)

            datacite.append(subjects)
        except KeyError:
            pass

        # Subject - special fields geo schemas
        # To BE DONE
        subject_fields = ["Main_Setting",
                          "Process_Hazard",
                          "Geological_Structure",
                          "Geomorphological_Feature",
                          "Material",
                          "Apparatus",
                          "Monitoring",
                          "Software",
                          "Measured_Property",
                          "Pore_Fluid",
                          "Ancillary_Equipment",
                          "Inferred_Deformation_Behaviour"]

        for subject_field in subject_fields:
            try:
                list_subjects = data[subject_field]
                if not isinstance(list_subjects, list):
                    list_subjects = [list_subjects]
                for subject in list_subjects:
                    if isinstance(subject, str) and len(subject):
                        subjectNode = NONE.subject(subject)
                        subjectNode.attrib['subjectScheme'] = subject_field
                        subjects.append(subjectNode)
            except KeyError:
                continue

        # Contributors
        try:
            contributors = NONE.contributors()

            contributor_list = data['Contributor']
            if not isinstance(contributor_list, list):
                contributor_list = [contributor_list]

            for dccontributor in contributor_list:
                contributor = NONE.contributor()
                try:  # not present in GEO schemas
                    contributor.attrib['contributorType'] = dccontributor['Contributor_Type']
                except KeyError:
                    pass

                name = dccontributor['Name']['Given_Name'] + ' ' + dccontributor['Name']['Family_Name']
                contributor.append(NONE.contributorName(name))

                affiliation_list = dccontributor['Affiliation']
                if not isinstance(affiliation_list, list):
                    affiliation_list = [affiliation_list]

                for affiliation in affiliation_list:
                    if isinstance(affiliation, dict):
                        contribAffil = NONE.affiliation(affiliation['Affiliation_Name'])
                        if affiliation['Affiliation_Identifier']:
                            contribAffil.attrib['affiliationIdentifier'] = affiliation['Affiliation_Identifier']
                            contribAffil.attrib['affiliationIdentifierScheme'] = 'ROR'
                        contributor.append(contribAffil)
                    else:
                        contributor.append(NONE.affiliation(affiliation))

                idf_list = dccontributor.get('Person_Identifier', [])
                if not isinstance(idf_list, list):
                    idf_list = [idf_list]
                for identifier in idf_list:
                    if 'Name_Identifier' in identifier:
                        nameIdf = NONE.nameIdentifier(identifier['Name_Identifier'])
                        if 'Name_Identifier_Scheme' in identifier:
                            nameIdf.attrib['nameIdentifierScheme'] = identifier['Name_Identifier_Scheme']
                        contributor.append(nameIdf)

                contributors.append(contributor)

            # GEO 'Contact person' is a special case of contributerType: contactPerson
            try:
                contributor_list = data['Contact']
                if not isinstance(contributor_list, list):
                    contributor_list = [contributor_list]
                for dccontributor in contributor_list:
                    contributor = NONE.contributor()
                    contributor.attrib['contributorType'] = 'ContactPerson'
                    name = dccontributor['Name']['Given_Name'] + ' ' + dccontributor['Name']['Family_Name']
                    contributor.append(NONE.contributorName(name))

                    affiliation_list = dccontributor['Affiliation']
                    if not isinstance(affiliation_list, list):
                        affiliation_list = [affiliation_list]

                    for affiliation in affiliation_list:
                        if isinstance(affiliation, dict):
                            contribAffil = NONE.affiliation(affiliation['Affiliation_Name'])
                            if affiliation['Affiliation_Identifier']:
                                contribAffil.attrib['affiliationIdentifier'] = affiliation['Affiliation_Identifier']
                                contribAffil.attrib['affiliationIdentifierScheme'] = 'ROR'
                            contributor.append(contribAffil)
                        else:
                            contributor.append(NONE.affiliation(affiliation))

                    idf_list = dccontributor.get('Person_Identifier', [])
                    if not isinstance(idf_list, list):
                        idf_list = [idf_list]
                    for identifier in idf_list:

                        if 'Name_Identifier' in identifier:
                            nameIdf = NONE.nameIdentifier(identifier['Name_Identifier'])
                            if 'Name_Identifier_Scheme' in identifier:
                                nameIdf.attrib['nameIdentifierScheme'] = identifier['Name_Identifier_Scheme']
                            contributor.append(nameIdf)

                    contributors.append(contributor)
            except KeyError:
                pass

            datacite.append(contributors)
        except KeyError:
            pass

        # Date handling
        # -Updated
        dataciteDates = NONE.dates()
        try:
            date = data['System']['Last_Modified_Date']
            dataciteDate = NONE.date(date)
            dataciteDate.attrib['dateType'] = 'Updated'
            dataciteDates.append(dataciteDate)
            datacite.append(dataciteDates)
        except KeyError:
            pass

        # -Available
        try:
            date = data['Embargo_End_Date']
            dataciteDate = NONE.date(date)
            dataciteDate.attrib['dateType'] = 'Available'
            dataciteDates.append(dataciteDate)
            datacite.append(dataciteDates)
        except KeyError:
            pass

        # -Withdrawn
        try:
            date = data['System']['Withdrawn_Date']
            dataciteDate = NONE.date(date)
            dataciteDate.attrib['dateType'] = 'Withdrawn'
            dataciteDates.append(dataciteDate)
            datacite.append(dataciteDates)
        except KeyError:
            pass

        # -Start / end collected
        try:
            date_start = data['Collected']['Start_Date']
            date_end = data['Collected']['End_Date']
            dataciteDate = NONE.date(date_start + '/' + date_end)
            dataciteDate.attrib['dateType'] = 'Collection'
            dataciteDates.append(dataciteDate)
            datacite.append(dataciteDates)
        except KeyError:
            pass

        datacite.append(dataciteDates)

        # Language
        try:
            datacite.append(NONE.language(language))
        except KeyError:
            pass

        # ResourceType

        # List as defined by Ton/Maarten/Frans 20190603
        dictResourceTypes = {'Dataset': 'Research Data',
                             'DataPaper': 'Method Description',
                             'Software': 'Computer Code',
                             'Model': 'Model',
                             'Text': 'Other Document'}

        ''' teclab / hptlab  for now only Model has been added in the dict above
        "Dataset": "Datapackage",
        "DataPaper": "Method",
        "Software": "Software",
        "Model": "Model",
        "Text": "Other document"
        '''

        try:
            resourceTypeGeneral = data['Data_Type']
            resourceTypeLabel = dictResourceTypes[resourceTypeGeneral]
            resourceType = NONE.resourceType(resourceTypeLabel)
            resourceType.attrib['resourceTypeGeneral'] = resourceTypeGeneral
            datacite.append(resourceType)
        except KeyError:
            resourceType = NONE.resourceType('Other Document')
            resourceType.attrib['resourceTypeGeneral'] = 'Text'
            datacite.append(resourceType)
            pass

        # Related identifiers
        # For backward compatibility check for Related_Datapackage as well
        related_resources = []
        if 'Related_Resource' in data:
            related_resources = data['Related_Resource']
        elif 'Related_Datapackage' in data:
            related_resources = data['Related_Datapackage']

        relatedIdentifiers = NONE.relatedIdentifiers()
        try:
            for identifier in related_resources:
                relatedIdentifier = NONE.relatedIdentifier(identifier['Persistent_Identifier']['Identifier'])
                relatedIdentifier.attrib['relatedIdentifierType'] = identifier['Persistent_Identifier']['Identifier_Scheme']
                # Keep the split here for backward compatibility. It will not interfere with the new way Relation_Type is saved to yoda-metadata.json
                relatedIdentifier.attrib['relationType'] = identifier['Relation_Type'].split(':')[0]
                relatedIdentifiers.append(relatedIdentifier)
        except KeyError:
            pass

        if len(relatedIdentifiers) > 0:
            datacite.append(relatedIdentifiers)

        # Version
        try:
            datacite.append(NONE.version(data['Version']))
        except KeyError:
            pass

        # Rights
        try:
            license = data['License']
            license_uri = data['System']['License_URI']

            access_restriction = data['Data_Access_Restriction']
            access_rights = ''
            access_rightsURI = ''
            if access_restriction:
                if access_restriction.startswith('Open'):
                    access_rights = 'Open Access'
                    access_rightsURI = 'info:eu-repo/semantics/openAccess'
                elif access_restriction.startswith('Restricted'):
                    access_rights = 'Restricted Access'
                    access_rightsURI = 'info:eu-repo/semantics/restrictedAccess'
                elif access_restriction.startswith('Closed'):
                    access_rights = 'Closed Access'
                    access_rightsURI = 'info:eu-repo/semantics/closedAccess'

            rightsList = NONE.rightsList()
            if license != "Custom":
                rights = NONE.rights(license)
                rights.attrib['rightsURI'] = license_uri
                rightsList.append(rights)
            rights = NONE.rights(access_rights)
            rights.attrib['rightsURI'] = access_rightsURI
            rightsList.append(rights)
            datacite.append(rightsList)
        except (IndexError, KeyError):
            pass

        # Descriptions
        try:
            descriptions = NONE.descriptions()
            descriptionNode = NONE.description(data['Description'])
            descriptionNode.attrib['descriptionType'] = 'Abstract'
            descriptions.append(descriptionNode)

            datacite.append(descriptions)
        except KeyError:
            pass

        # GeoLocation
        try:
            geoLocations = NONE.geoLocations()
            location_present = False
            for geoloc in data['GeoLocation']:
                location_present = True
                spatial_description = geoloc['Description_Spatial']

                lon0 = str(geoloc['geoLocationBox']['westBoundLongitude'])
                lat0 = str(geoloc['geoLocationBox']['northBoundLatitude'])
                lon1 = str(geoloc['geoLocationBox']['eastBoundLongitude'])
                lat1 = str(geoloc['geoLocationBox']['southBoundLatitude'])

                geoLocation = NONE.geoLocation()

                if spatial_description:
                    geoLocationPlace = NONE.geoLocationPlace(spatial_description)
                    geoLocation.append(geoLocationPlace)

                if lon0 == lon1 and lat0 == lat1:  # dealing with a point
                    geoLocationPoint = NONE.geoLocationPoint()
                    geoLocationPoint.append(NONE.pointLongitude(lon0))
                    geoLocationPoint.append(NONE.pointLatitude(lat0))
                    geoLocation.append(geoLocationPoint)
                else:
                    geoLocationBox = NONE.geoLocationBox()
                    geoLocationBox.append(NONE.westBoundLongitude(lon0))
                    geoLocationBox.append(NONE.eastBoundLongitude(lon1))
                    geoLocationBox.append(NONE.southBoundLatitude(lat0))
                    geoLocationBox.append(NONE.northBoundLatitude(lat1))
                    geoLocation.append(geoLocationBox)

                geoLocations.append(geoLocation)

            # alleen toevoegen als er werkelijk locaties zijn
            if location_present:
                datacite.append(geoLocations)

        except (IndexError, KeyError):
            pass

        # OK Funding references
        try:
            fundingReferences = NONE.fundingReferences()
            for reference in data['Funding_Reference']:
                fundingRef = NONE.fundingReference()
                fundingRef.append(NONE.funderName(reference['Funder_Name']))
                try:
                    fundingRef.append(NONE.awardNumber(reference['Award_Number']))
                except KeyError:
                    pass
                fundingReferences.append(fundingRef)

            datacite.append(fundingReferences)
        except KeyError:
            pass

        # Add entire structure
        element.append(datacite)
